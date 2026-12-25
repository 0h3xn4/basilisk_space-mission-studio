# Decisions

Choices made where the brief (`docs/ui/UI_OVERHAUL.md`) or the plan
(`docs/ui/UI_OVERHAUL_PLAN.md`) is silent, each with a one-line rationale.
The user's own answers to the plan's questions are in the plan's §9.
Newest milestone first.

## The app icon shows a mission (2026-11-17)

The owner's request: the icon did not show what the tool does; the Earth
must look like the Earth; the icon must be visible in dark mode on Ubuntu
and Windows.

- **A scene, not an object:** the Earth, an orbit (solid where flown,
  dashed ahead), a satellite with a beam to a ground station, the Sun.
  Why: each stands for something the tool analyses (orbits, pointing and
  power, passes and links, eclipses); a lone satellite showed hardware
  only.
- **The Earth is the bundled Blue Marble texture**, projected onto a lit
  globe once (about 22 ms warm, 100 ms the first time in a process with
  the JPEG decoder and numpy still to load) and scaled for every size.
  Why: drawn blob continents read as a blue ball; the texture is already
  bundled and public domain, so no new asset or dependency.
- **Africa, the Mediterranean and Europe in view** (centre 20 deg E,
  20 deg S). Why: the most recognisable outline in the visible cap.
- **No eye shape:** the planet is cut by the plate's corner and the orbit
  is an open arc. Why: the first icon, a disc in a centred ring, read as
  an eye at 16-32 px.
- **The scene replaces the satellite on #276's plate.** #276 (merged while
  this was open) kept the satellite and added the plate, the rim, every
  hicolor size, the SVG and the `.ico`. The owner chose the scene ("I want
  your new design"). Why: the plate, its tests and the packaging carry
  any drawing; only the drawing changes.
- **The plate and rim in the scene's navy:** `plate` `#1A2C57`, flat at
  the top and deepening to `#0A1128`, `rim` `#5B7FC7`. Why: the scene's
  colours; they still meet #276's measured 3 : 1 on every dark and light
  panel (the rim 3.33 : 1 on #303030, the lowest) and on the Windows dark
  taskbars.
- **The scene cuts its own shapes to the plate,** not with a clip path.
  Why: `QSvgGenerator` writes no clip paths, so the SVG showed the orbit
  and the Earth outside the rim.
- **An AppUserModelID at start-up on Windows.** Why: without it the
  taskbar groups the window under `pythonw.exe` with Python's icon.

## The 3D View live (2026-11-10)

The owner's request: the 3D View must also work as a live renderer. This
entry adds to "The 3D View as a renderer: three.js" below.

- **A probe in the dynamics task, not samples between run chunks.** A
  Python `sysModel.SysModel` added last to the dynamics task reads each
  spacecraft's state every N steps. Measured: about 1 µs a dynamics step
  and 50 µs a sample (template 06, 43,200 steps of 0.1 s: +4 %; template
  01, a sample every step: +19 %, 0.15 s). Sampling between chunks
  instead needs one `ExecuteSimulation` call per sample and, in
  `run_live`, a result extraction that costs O(samples) each time. Why:
  the probe is cheaper, samples at exact step times, and works the same
  in Mission Sequences (which have no `run_live`) and segmented runs.
- **The probe reads, and is added after the seeds.** It reads the state
  message and the attitude message the results use, and is added after
  `assign_rng_seeds`, so it has no seed and is not in the provenance.
  Why: no number may change. Checked: every template's golden
  fingerprint is the same, as JSON text, with the probe and without it,
  and the golden and regression tests pass with the probe on.
- **An engine change during the overhaul.** CLAUDE.md allows UI changes
  only; the owner asked for a live view, which needs the run's states as
  they are computed. The change is a module that exists only when the
  live view is on, and a field on the service. Why: the owner's request;
  no output changes.
- **How often:** 200 samples an orbit (the shortest at the start), in
  whole dynamics steps; with a pace, at least 20 a real second where the
  step allows; at most 20,000 a run (100,000 paced). Why: smooth enough
  to watch, small enough for the page.
- **Pacing in the probe, on the worker thread:** it sleeps while the
  simulated time is ahead of the wall clock times the factor, in 50 ms
  slices, and stops waiting on Cancel. A run more than 1 s behind starts
  its pace again. Why: the run itself waits; nothing else needs a clock.
- **The GUI drains the feed 20 times a second,** at most 400 samples
  (2,400 spacecraft states) a tick, measured at most 17 ms. Why: the GUI
  thread's 50 ms budget.
- **The frames' Earth rotation, Sun, Moon and line of sight are computed
  in Python** by `scene3d.extend_scene`, which `build_scene` now uses
  too. Why: one source of truth for a finished run and a live one.
- **At the end, the result replaces the live frames** (`set_run`, built
  off the GUI thread as before), in the same view, with the camera kept
  and the newest time shown (or the time the user went back to). Why:
  the result has every series; the live frames have only states.
- **The 3D View opens when a live run starts and stays open at the end,**
  rather than switching to the plots. Why: the user asked to watch it.
- **Not in SIL mode.** Why: `sil.runner` builds its own services and
  bridge; adding the probe there is left for later.
- **Reduced quality from the start on a software renderer** (the WebGL
  renderer's name contains SwiftShader, llvmpipe, softpipe or Software);
  the switch after slow frames stays. A quality chosen in Show is kept
  over the page's own. Why: the first frames were slow before the switch.
- **"Go live" uses the bundled `circle-dot` icon.** Why: no new icon.

## Vizard removed (2026-11-10)

The owner: "I don't want any trace of vizard left in spacemissionstudio".
**Results › 3D View** is the app's 3D view.

- **Everything goes:** the playback file, the live stream, starting a
  Vizard, its settings, Run options, export row, commands, icons, CLI
  options, scenario fields and the controllers' messages that only fed
  its panels. Why: the owner's request.
- **The controllers' telemetry that feeds logs, results and events stays**
  (`last*Km`, the battery, the fuel tank, the access messages, the
  model's `.obj` groups). Why: no result may change; the golden outputs
  are unchanged.
- **Old files open; the retired fields are dropped on load and recorded**
  (`schema/migrations.py`, step "retired fields", in the run's
  `scenario_file_migrations`), and `Scenario.from_dict` drops them too.
  Why: every saved scenario has them, and the loader refuses unknown
  keys; stored run records (bundles, the run store, autosave) are read
  through `from_dict`.
- **No schema version change (it stays 4).** Why: files without the
  fields open in 2.6.0, where they had defaults (checked: the 32
  regenerated templates load and validate with 2.6.0's own code); a new
  version would only stop 2.6.0 from opening files saved now.
- **The migration names the retired fields;** nothing else in the product
  does. Why: it must recognise them.
- **`SimulationService` takes `model_base_dir`.** Why: the Vizard request
  carried the folder a model's relative mesh paths are read from; the GUI
  and the command line now pass it directly, so the model analyses read
  the same files as before.
- **The CLI refuses a `--vizard-*` option as an unknown argument** (exit
  status 2). Why: the simplest; no special message keeps the name alive.
- **The network guard's loopback allowance stays.** Why: it was never for
  Vizard alone: the SIL socket (127.0.0.1), Basilisk's import-time request
  sent to a closed local port and local name lookups use it.
- **The temporary-folder kind for Vizard's model files is removed.** A
  folder of that kind an earlier version left behind after a crash is no
  longer cleaned up at start. Why: no trace; such folders are rare and
  small.
- **Records stay as written** (CHANGELOG releases, HISTORY, AUDIT, past
  decisions, the UI overhaul plan and screenshots, audits, SRelD issues of
  past releases); `tests/gui/test_shell_reachability.py` leaves out the
  plan's rows that name the removed program. Why: records describe what
  was true then.
- **SRS-I-08, ICD-08 and security analysis S-05, S-06 and S-11 are
  retired** with a one-line note, not deleted. Why: their numbers stay
  taken, so references elsewhere still resolve.

## The 3D View as a renderer: three.js (2026-11-10)

The owner's request: the 3D View must become a renderer, as close as
possible to a dedicated mission visualizer, and later also show a run
live. This entry supersedes "plotly.js, not a new 3D library" of the
2026-11-09 entry below.

- **three.js 0.187.0 (MIT), bundled, not plotly.js:** plotly.js draws
  charts; it has no textures, no lights from a direction, no camera
  inside the scene and no per-frame control of objects, and moving a
  model meant re-sending its vertices every frame. three.js is the
  common permissive WebGL library, runs in the same Qt WebEngine view
  (WebGL 2 with software rendering, checked), and is one 770 KB file.
  Why: the smallest library that does the job; no Qt 3D (its Quick 3D
  part is GPL, and it would be a second rendering stack).
- **One classic script, built by a checked-in script:** a page opened
  from `file://` cannot load ES modules (Chromium's rule for file
  origins), so three.js and its `OrbitControls` are bundled by esbuild
  into one script from a pinned `package-lock.json`
  (`scripts/build_three_bundle.py`, reproducible byte for byte). Why: no
  npm or Node at run time or install time.
- **NASA's images, resized, in the package:** Blue Marble (SVS 2915) for
  the Earth, Deep Star Maps 2020 (SVS 4851) for the sky, 4096 x 2048 and
  2048 x 1024 JPEGs (4.4 MB with three.js), public domain with NASA's
  credit (`scripts/prepare_mission_view_textures.py`,
  `docs/THIRD_PARTY_ASSETS.md`). Why: offline, redistributable, and the
  sources are the reference images of their kind. No Moon texture and no
  night lights: not needed for a first version, and one image fewer to
  clear.
- **The page is static in the package** (`gui/assets/mission_view/`),
  not written to a temporary folder; Python sends the theme's style and
  the scene as data (`MV.setStyle`, `MV.load`). Why: the page's code is
  a reviewable `.js` file, and a theme change restyles without reloading
  textures. The page holds no colour, font or size of its own: they come
  from `theme/mission_view_style.py`.
- **Floating origin:** every frame, positions (kilometres, double
  precision in JavaScript) are taken relative to the camera's focus
  before they reach the GPU's single precision, with a logarithmic depth
  buffer. Why: a 1 m spacecraft 7,000 km from the Earth's centre and the
  Moon at 400,000 km in one view, without jitter or depth fighting.
- **The geometry is computed in Python** (`engine/scene3d.py`: normals
  with a 30 degree crease, the Moon, the ground track, each station's line
  of sight above its own minimum elevation, the altitude), off the GUI
  thread, and tested there. Why: the same numbers in tests and view, and
  the page only draws.
- **Space is black and the depicted colours are the same in both
  themes;** the overlays (time panel, labels) take the theme's raised
  surface and text. Why: they are things, not interface; the overlays are
  interface.
- **Reduced quality, chosen by the page:** when the median of five
  frames takes over 50 ms (under 20 frames a second), the page switches
  to 2k textures, no atmosphere rim, no antialiasing and one pixel per
  screen pixel, and the **Show** menu shows it ticked. Measured at
  1296 x 720 in software rendering: 67 ms full, 40 ms reduced. Why: the
  view stays usable on machines without a graphics card; the user can
  switch it back.
- **Live playback is a later step:** the page's arrays grow and its frame
  logic reads their length, so samples can be appended
  (`MV.append`) without a new design.

- **Software WebGL where no driver can start it:** the web views add
  Chromium's `--enable-unsafe-swiftshader`. The Windows CI machines (and
  some virtual machines and remote desktops) could not create a WebGL
  context at all, so the 3D View drew nothing. With the flag Chromium
  falls back to SwiftShader; "unsafe" concerns untrusted web content,
  and the views load only the app's own files (`webengine_setup`). If
  WebGL still cannot start, the page says so in the view instead of
  failing on every frame. `--disable-domain-blocking-for-3d-apis` too:
  after a lost context Chromium blocked WebGL for the shared `file://`
  origin until the app restarted. A quality switch keeps the renderer
  (a second context failed on software GL).

## Landing page at start-up (2026-11-10)

The owner's request: the app starts on a landing page, not on the last
session's work, and closes cleanly. The owner decided: earlier runs only
with their scenario; Home with nothing open; the window's size, position
and panels kept.

- **An explicit "scenario open" state in the main window** (one flag, one
  method that switches it, `MainWindow._set_scenario_open`), not a window
  without an editor scenario: the editor keeps its blank default inside.
  Why: the smallest change; every view and command keeps a scenario to
  read, so nothing can fail on "no scenario".
- **New Scenario, Open..., a recent file, a template (opened or customized)
  and accepting the crash-recovery prompt open a scenario.** No IDM-CIC or
  CCSDS import creates a scenario: both import into a spacecraft of the
  open one, so they need one open. Why: they are every way a scenario
  reaches the editor.
- **No "Close scenario" command:** once a scenario is open, opening another
  replaces it, as before. Why: not asked for; the landing page is for the
  start.
- **A stored run belongs to the scenario of the same name** (superseded
  on 2026-12-13 by F7-1 for runs saved since; a run saved before is still
  matched so) (the `name` of
  the scenario recorded with the run, compared exactly after trimming
  spaces). Why: the run store records the scenario as it ran, with its
  name, but not the file's path (the provenance names the file only, and
  only for a run of an unchanged file); adding the path would change the
  run store's format.
- **Consequences of matching by name:** a template opened as shipped (or
  customized, untitled) lists the runs of every scenario with its name,
  its own earlier runs included; two different files with the same name
  share their runs; a run made before a rename stays with the old name.
  Why: the same names the run lists already show; nothing is deleted.
- **New Scenario lists no earlier runs:** a new scenario has none. Why:
  its default name ("new scenario") would otherwise gather every blank
  scenario's runs.
- **The runs made since the scenario was opened stay listed** for as long
  as it is open, even if it is renamed; failed runs and Monte Carlo
  batches (listed for the session only, as before) follow the same rule.
  A run still going when another scenario is opened is kept and saved, but
  listed with its own scenario. Why: "runs made in the current session
  stay listed"; switching scenario shows that scenario's runs.
- **The empty state replaces the area's header too** (its commands are
  disabled anyway), with New Scenario as the primary action, Open... and
  Go to Home. Why: the design rules' "every empty state has its primary
  action"; a header of disabled buttons says nothing.
- **Disabled while nothing is open:** Save, Save As, Change History, Undo
  and Redo, Run and the run modes, Live plot, Vizard Configuration, Open
  Monte Carlo Results, Clear Time Cursor, 3D Model, Export Orbits as CCSDS,
  the analyses' and Flight Software's page commands, Explain. Launch
  Vizard, Check a CCSDS File, Check Reference Data, the panels, the
  theme, Settings and Help stay. Why: the first list works on the
  scenario or shows its pages; the second does not.
- **The command palette** lists disabled commands greyed, as before, and
  leaves out the scenario's pages, the run views' tabs and the series
  while nothing is open. Why: they would lead to an empty state.
- **Problems are empty while nothing is open** (the blank default's
  problems are not the user's), and an open scenario's problems only
  count (G8). Why: nothing open has nothing to fix.

## The 3D view, and no Vizard download (2026-11-09)

- **Our own 3D view, not another program:** what the user sees must not
  depend on a third party's build or its telemetry. A view drawn by the
  app itself is covered by the guard, the interceptor and the audit.
- **plotly.js, not a new 3D library:** it is already installed and
  offline, draws WebGL meshes, and the 3D model editor uses it; no new
  dependency (CLAUDE.md).
- **Playback in the page:** each frame is computed in JavaScript from
  arrays sent once, so playback costs the GUI thread nothing.
- **Follow centred on the spacecraft:** WebGL's single precision cannot
  show metres 7,000 km from the origin.
- **Approximate Earth rotation and Sun:** standard closed-form formulas,
  good to a fraction of a degree, are enough to see; the run's own
  numbers stay in the plots and exports.
- **A Results tab, not a dock:** it is a view of the last run, like the
  plots; the time cursor joins them.
- **No download and no search for Vizard:** a program the app starts by
  itself must be one the user chose. Removing the download removes the
  only network use the app made for a third-party program.

## Network use, offline mode and the installers' packages (2026-11-09)

- **Enforce, then observe:** a gateway and a guard inside the tool, and
  an audit from outside it (strace in CI); a colleague can repeat the
  second with their own firewall, without trusting the first.
- **The guard is an audit hook, not a monkeypatch:** PEP 578 hooks see
  every socket call of any Python code, Basilisk's and plugins' too, and
  cannot be removed by later code; a patched `socket` could be bypassed.
- **Refuse rather than log only:** a network use outside a download is a
  defect, so it fails where it happens and is logged; a log alone would
  be read after the fact.
- **Offline is a setting, lockable by a file:** **Settings > Network**
  for a user; a machine-wide file, or an environment variable, for an
  administrator, which the user cannot override (no admin rights needed
  to read it; an unreadable file counts as offline).
- **A section of Settings, not a toolbar switch:** offline is set once
  per computer or per user, not toggled during work.
- **Local loopback stays open:** software-in-the-loop runs and Vizard's
  stream use 127.0.0.1; listening on any other address is refused.
- **Hashes in their own file:** `constraints.txt` stays the readable pin
  list CI installs editable with; hash-checking mode would refuse an
  editable install. The hashed file is generated, never edited, and a
  test fails when the two differ.
- **Every file PyPI publishes for Python 3.14, not one per platform:** a
  Linux on ARM user of `install.sh` gets the same check, and pip still
  picks the right file.
- **No source builds in the installers** (`--only-binary=:all:`): every
  pin has a wheel for Linux x86_64 and Windows x64 (the script checks),
  so a package's build script never runs on the build machine.
- **A Basilisk wheel the user supplies is not hash-checked:** it is their
  own build; its dependencies keep the plain pins.
- **CycloneDX for the bill of materials:** an open standard (ECMA-424)
  most scanners read; the file installed and its SHA-256 come from pip's
  own installation report, not from a second resolution.

## The definition of done (2026-11-03)

- **A bundle made elsewhere, reproduced in CI:** a small Linux bundle is
  test data, so every CI platform reproduces a result it did not make;
  regenerating it after a Basilisk requalification is a stated step.
- **The timing is a person's:** "under a minute, with an engineer who did
  not build it" cannot be automated honestly; the walkthrough and a form
  for the times are in `docs/definition-of-done.md`.

## Open data and the Python API (2026-11-03)

- **A thin API over the engine:** each function calls what the app and
  the command line call, so a script's number is the app's; the objects
  returned are the engine's own, not copies that could drift.
- **A version, not a promise of forever:** `API_VERSION` names the
  contract; a breaking change raises it and is in the changelog.
- **The guide's examples are the tests:** the test runs each example as
  written, so the reference cannot drift from the code.
- **Compare saved runs, not CSV folders:** the run store keeps each
  series with its units and the scenario as run; the CSV folders' headers
  do not say where a column name ends and its unit begins. `run --save`
  puts a command-line run in the same store as the app's.
- **A download is a command, never automatic:** `spaceweather-download`
  is the user's explicit request, as the app's consent prompt is.
## Chained inputs (2026-11-03)

- **The same function shows and computes:** the End of Life page's list
  comes from `lifetime.start_state`, which the estimate now uses, and the
  Budget page's from `run_contributors`, which the budget uses; a value
  shown cannot differ from the value used.
- **A caution, not a lock:** a run of an earlier version of the scenario
  is still a run; the page names what changed and lets the engineer
  decide to run again.
- **Only the propellant is edited:** the starting state belongs to the
  run (or to the scenario's orbit, chosen with **Start of scenario**); the
  propellant left is the value most often questioned, and an edited one
  is recorded as such in the calculation. The budget's contributors were
  already editable ("from last run" or a value).
- **No separate workflow page:** the chain is shown where the next step
  is taken (End of Life, Budget), the run's provenance shows the scenario,
  and Reports > Exports what was written from it; a page repeating them
  would add a place to look without adding a fact.

## Imported values (2026-11-03)

- **Kept in the scenario, not looked up:** the record keeps the values
  as read, so a later edit is told from the file, and the file's SHA-256,
  so a newer file is told from the one read. Neither needs the file to be
  there; without it the check says so.
- **A warning, not a refusal:** the scenario's values are what the user
  chose to run; a newer file may be meant or not. The warning says which
  file and how to take it, and the run records the state either way.
- **Absolute paths:** an import's file is wherever it was read from,
  rarely beside the scenario; a colleague without it sees "missing", the
  honest state. Meshes keep their paths as they were (relative ones
  stay relative).
- **CCSDS orbits and mass properties first:** these are the values the
  tool reads from another tool's file. TLE lines typed or pasted are in
  the scenario itself; catalog presets have their own record (Phase 5b);
  data files are hashed by every run (Phase 2).
## Every value with its unit (2026-11-03)

- **The control law over the header's comment:** `mrpFeedback.h` gives K
  as rad/s and Ki and the integral limit as N·m, which its own control
  law (`mrpFeedback.rst`) does not bear out. The editor shows the law's
  units and the models page gives both, with the derivation. Basilisk
  is not changed.
- **The header's spelling for SIL signals:** the residuals' units are
  read from the vendored payload headers as written ("Nm", "r/s"), not
  respelt: they are Basilisk's statement, and a guessed respelling could
  be wrong. A field without one shows "-".
- **Dimensionless fields stay bare, named in a test:** efficiencies,
  coefficients, fractions, MRPs, directions, counts and seeds show no
  suffix; the test lists each with its reason, so a new field without a
  unit fails until it has one or a reason.
- **The plots' units, not the exports':** the preference changes what
  the plots and the comparison show; the CSV exports stay SI, as
  recorded, so a file handed on never depends on a viewer's setting.
- **TDB named on the axis, not converted:** the elapsed time is the
  simulation's clock; the axis says so. Converting it to UTC would move
  every sample by milliseconds and change what the exports' `time_s`
  means.
## Plugins (2026-11-03)

- **Entry points, not a plugin folder:** an installed distribution's
  entry point (`spacemissionstudio.models`) has a name, a distribution
  and a version a run can record, and needs no path setting; a folder of
  scripts would have none of them.
- **Only the choices with a hook:** a plugin may add models to the link's
  atmospheric loss and the arrays' degradation (each a function the
  engine calls) and margin policies (values only). Sensors, actuators,
  flight-software modes, atmosphere and shadow models are wired into
  Basilisk and need the tool's code; offering them to plugins would mean
  a second, untested way of building a simulation.
- **Everything under the plugin's name:** its parameters are the area
  `<plugin>.*` and its rules `<plugin>.<rule>`, so a plugin cannot change
  or shadow a built-in value or rule, and every record says whose a value
  is. A name that is a built-in area is refused.
- **A failing plugin is left out, not fatal:** what it added is taken
  back and the reason shown, so a broken package never stops the tool or
  leaves half a model in a choice.
- **No sandbox:** a plugin is Python code installed by the user, with
  the user's rights, as any package is, and the guide says so. Loading
  can be turned off with `SPACEMISSIONSTUDIO_PLUGINS=0`.
- **The docs' example is the test's plugin:** the test runs the code of
  `docs/user-manual/plugins.md` as it is, and checks the command's
  output the page shows, so the page cannot drift from the code.

## The History view and labelled Undo (2026-11-02)

- **A dialog, from a command:** the default screens stay as they are
  ("keep the default UI uncluttered"); the history is one command away,
  in the Scenario area and the palette.
- **Read only:** the file is a record, only ever appended to by saves;
  the view and `history` never write it. Going back to an earlier value
  is Undo's (this session) or an edit's (it is then recorded too).
- **A spacecraft's filter keeps the scenario's own lines:** its creation
  and a replaced file belong to every spacecraft's story; scenario-wide
  values (the duration) do not, and are found by the field filter.
- **One description for both:** Undo's label and the history name a
  change from the same comparison (`history.changes`), leaving out the
  value marks and presets, so what the label says is what changes.

## Solar-array degradation (2026-11-02)

- **Two models, by the user's choice:** a yearly rate, simple and
  checkable against flight data, and the displacement-damage-dose fit,
  physically based for triple-junction cells. Both are NASA or NRL
  sources read for this (NTRS), each number cited with its page.
- **No SMAD-style table of rates by cell type:** none was found in a
  document that could be read here, so none is quoted. The yearly rate's
  default is one documented case (ISS P6, expected), and the page lists
  the flight data a project can choose its own from.
- **The dose has no default:** it depends on the orbit and the cover
  glass, and SpaceMissionStudio has no radiation-belt model; a made-up
  dose would be a made-up result. The run is refused without one, naming
  the parameter and SPENVIS.
- **Base-10 logarithm:** the paper writes "log"; its figures only fit
  base 10. The page and the model say this is an inference, with the
  test that checks it.
- **Every panel set each step, before the panels read it:** Basilisk's
  `simpleSolarPanel` reads its efficiency every step, so a small module
  sets it; the framework is unchanged. A long run passes the time already
  flown to each segment.
- **The one-off factors only with a model:** "none" stays exactly what a
  run did before.

## The gases' attenuation of the link, ITU-R P.676-13 (2026-11-02)

- **ITU-R P.676, Annex 2's instantaneous methods:** the user chose
  P.676 for the link losses. Annex 2 gives the slant path from the
  station's surface conditions in closed form; Annex 1's ray tracing
  needs a profile of the atmosphere that a project rarely has.
- **Water vapour by method 1 (Sec. 2.1), not 2:** method 2 needs the
  integrated water-vapour content, and Part 2 for its coefficients;
  method 1 needs only the surface density, the same input as oxygen.
  Part 2 is therefore not fetched: nothing unused is downloaded.
- **Part 1 fetched at installation, by the user's choice:** the ITU's
  file is not committed. The installers and CI download it from the ITU
  and check it against its size and SHA-256 written in the code, as
  Basilisk's support data; runs only read it. The 79 lines of Annex 1's
  Tables 1 and 2 are physical measurements, in the code with their
  citation, and no other part of the Recommendation is.
- **One set of surface conditions for every station:** the parameters
  are a project's, like the other link rules. Their defaults are the
  Recommendation's own "Standard" atmosphere (P.835's mean annual global
  reference), named as such.
- **Outside the method's range, its edge and a warning:** below 5 deg the
  loss at 5 deg (optimistic, warned); below 1 GHz the loss at 1 GHz
  (pessimistic by hundredths of a dB, warned); above 350 GHz refused.
  Extending the method would invent numbers it does not give.
- **The geometric elevation, from the geodetic horizon:** the same one
  the run records, so the live gate and the post-run margin agree; the
  apparent elevation needs a refraction model the run does not have, and
  differs by under 0.2 deg above 5 deg. The page says so.
- **The default is `none`:** every run, budget and export reads as
  before; the new parameters appear in records as parameters do.

## The change history's author (2026-11-02)

- **A plain file, not the app's settings store:** the command line saves
  scenarios too and must record the same name; Qt's INI encoding (quoted
  commas, escaped non-ASCII) would need Qt to read back. A one-line UTF-8
  file reads the same everywhere.
- **Kept when editing finishes:** no Save button for one field; the note
  says what saves will record.

## The change history (2026-11-02)

- **Found by comparing, not by listening:** a save compares the file on
  disk with what it writes. Every way of changing a scenario (a form,
  the JSON view, a command, a generator) is recorded the same, and none
  can forget to report itself.
- **One line per value, JSON Lines, only appended to:** a history is
  never rewritten, so it can be trusted, and a damaged line loses only
  itself.
- **The marks are not values:** an override's line carries the mark's
  reason; the marks and preset records are already the record of those
  values.
- **The save before the history:** a history that cannot be written must
  not lose the user's work; it is reported.
- **The user name until Settings has one:** Section 10's answer, the
  operating-system user name as the default.

## The tabular atmosphere (2026-11-02)

- **Basilisk's own tables:** the user had no table and no reference
  result. Basilisk ships three Earth profiles with recorded sources and
  conditions, read by its own reader; they are the choices, and nothing
  else is made up.
- **In the scenario, as the other atmospheres:** the atmosphere was
  already the scenario's choice (`atmosphere_model`); the table is a
  field beside it, written only when used.
- **A lifetime uses the same table:** otherwise a tabular scenario's
  lifetime would silently use NRLMSISE-00. Its warning says what the
  profile leaves out (the solar cycle; all drag above its top).
- **Above the top, zero and a warning:** the table says nothing there;
  extrapolating would invent a density.

## Shadowing bodies (2026-11-02)

- **One eclipse module per body, combined here:** Basilisk's module with
  several bodies takes only the nearest one's shadow, so it cannot give a
  lunar eclipse of an Earth orbiter. The framework stays as it is; a
  module of SpaceMissionStudio's multiplies the sunlight each body's
  module leaves.
- **The product:** two bodies shading at once are rare (an Earth orbiter
  in the penumbra of both); the product treats the shadows as
  independent and is exact whenever only one body shades. The page says
  so.
- **The default stays the central body:** every run reads as before; the
  other model costs a module per body and per spacecraft.
- **The re-entry criterion and debris rules stay parameters:** both
  altitudes and both disposal rules are named parameters with their own
  criteria; a choice of model would select nothing a project file cannot
  already set.

## Margin policies (2026-11-02)

- **A policy sets parameters, it does not replace them:** each margin
  stays one named parameter with one source; the policy is a set of
  values for them. A project's own value replaces the policy's, so the
  plan's "user" profile is the project file itself, not a third model.
- **Only the differences the repository records:** the summary table's
  10 % residual and 20 % uncertainty, already in the budget's note. No
  other value of the table is written here; the policy says so.
- **The default sets nothing:** with AD10's equations no record, note or
  trace changes, and a record shows `set_by_models` only when a policy
  set a value.

## Selectable models (2026-11-01)

- **A choice is a parameter:** one way to set it (the project file), one
  list of what is in effect (`assumptions`, the Assumptions page), one
  record of what changed (`configuration`). A model registry of its own
  would have needed all three again.
- **The model is declared apart from the parameter:** the parameter says
  which; the model says what it does, on what, assuming what, from which
  reference, checked by which tests. A test fails when a model's evidence
  names a test that does not exist.
- **The default is the earlier behaviour:** no batch, run or export
  changes until a project chooses.
- **A batch keeps the statistic it was run with,** as a run is read with
  its own configuration: a batch opened later reads the same, whatever
  the project file says by then. Re-running the batch is the way to apply
  another; the run table's CSV has every run's offsets for any other
  statistic.
- **The command line's spread lines stay as they were:** the statistic is
  a line of its own after them, so the golden baseline, which records
  them, is unchanged.

## Presets: one record per spacecraft (2026-11-01)

The user's choice, of two offered: one record per spacecraft rather than
a mark on each key value.

- **The values kept, not looked up again:** comparing with the preset as
  the code builds it today would make a scenario look edited after a
  preset's numbers change in a later version. The record keeps the
  numbers the spacecraft was given, as the form added them (rounded to
  its fields), so "as the preset gave it" means exactly that.
- **Numbers only:** a preset's text and choices (an attitude mode) are
  part of the spacecraft and seen in its form; the record is about the
  values an engineer would have had to invent.
- **The orbit left out:** a preset's orbit is a placeholder that the
  engineer replaces at once.

## Computed and overridden values in Explain and Results (2026-11-01)

- **Changed values listed, computed ones counted:** a Walker
  constellation marks hundreds of computed values; listing each would
  bury the one an engineer replaced. A value still as computed is
  counted; a changed one gets its line.
- **The provenance line names them only when there are some:** the
  default line is as before.

## What a changed computed value changes (2026-11-01)

- **Analytic, not simulated:** the note updates as the field is typed;
  a run per keystroke is out of the question, and the first-order J2
  formula is the one that computed the Sun-synchronous value, so it is
  the right measure of what departing from it does.
- **One rule for "Sun-synchronous":** Explain's `explain.sso_tolerance_deg`,
  so the note never says "not Sun-synchronous" for an orbit Explain still
  labels SSO.
- **A line of its own:** the status line stays as it was; the
  consequence goes under it, and only while the value differs.

## Computed and overridden values from the generators (2026-11-01)

- **Only what was computed:** a Walker satellite's semi-major axis,
  RAAN and anomaly are the generator's; its inclination, eccentricity and
  argument of periapsis are the values typed, unless J2 turns them into
  osculating ones. Marking typed values as computed would say the tool
  chose them.
- **Presets are left for a decision:** a preset is a starting point
  spread over dozens of fields; one mark per field would make the marks
  unreadable. Recording "made from preset X" once per spacecraft, or
  marking only the values a preset is known for (mass, drag area), are
  the options.

## Computed and overridden values in the editor (2026-11-01)

- **A note under the field, only when it has a mark:** a field without
  one looks as before, so the default form is unchanged.
- **The reason is asked for when the engineer chooses to give one:** an
  edit stays an edit; asking at every keystroke would interrupt typing,
  and refusing the edit would hide what the field is for.
- **A mark goes with what it marked:** removing a spacecraft, or giving
  its orbit as a Cartesian state or a TLE, leaves no mark pointing at
  nothing; the scenario stays valid.
- **Orbit buttons first:** they are the one place the editor writes a
  computed value into a field the engineer then edits. The wizard,
  generator and presets come next.

## Computed and overridden values (2026-11-01)

- **Marks beside the values, not in them:** a value stays a plain number
  in its field, so every reader of the file, the engine and every test
  see the same scenario. The marks are a list of their own, keyed by a
  path, and a scenario without them is byte-for-byte what it was.
- **"Edited" is a status, not an error:** the plan marks a computed value
  "until edited". An edit is the engineer's choice; refusing it would
  hide the field's purpose. An override is the one that needs a reason,
  because it says the computed value was seen and replaced.
- **Exact comparison for "computed":** the field holds the number the
  tool wrote, and JSON keeps a float exactly, so any tolerance would only
  hide an edit.
- **No version bump:** like `config_file`, the field is written only when
  used, so files without marks still open in older versions. A version
  bump would have made every file unreadable to them.
- **No cap on the number of marks:** the 20 MB file limit bounds them.

## The scenario file's limits, with their rules (2026-10-31)

- **Only the limits that are choices get a rule:** a cap such as 3660
  days or 1000 spacecraft is a choice someone made, so its reason is
  worth stating. A check that a mass is positive or an eccentricity below
  1 states its rule in its message; 330 hand-written rule entries saying
  "a mass must be positive" would add text, not transparency.
- **An error stays an error:** a limit is not overridable. Its rule says
  so, and that the limit is a constant of the code, not a parameter.
  Making such a limit a parameter would let a project file accept what
  the run cannot do (the 100-day single run) or what no real scenario
  needs.
- **The rule rides on the exception:** `ScenarioValidationError` keeps
  its message as before and adds `finding`, so every caller that shows
  `str(exc)` is unchanged.

## The run's warnings, with their rules (2026-10-31)

- **A finished run's warning is not overridden:** it says how to read the
  results (a re-entry, a drift, the forecast space weather read), so its
  override says that, not "run it as it is".
- **A saved run keeps its rules beside the text:** `run.json`'s
  `warning_rules` is a list parallel to `warnings`. The text stays where
  every version reads it, so the format version does not change; an
  unknown rule reads back as plain text rather than failing the load.
- **The tooltip, not a new view:** Results' warning note keeps its text
  and shows the rules on hover, keeping the default view uncluttered.
- **Notes stay notes:** the budget's notes and Explain's gravity fidelity
  notes describe a model, not a finding against a limit; a 3D model's and
  a SIL report's warnings are shown in their own views and are left for
  a later step.

## Structured warnings in the app (2026-10-31)

- **On hover, not in a column:** the brief keeps the default UI
  uncluttered, and a warning's rule is detail asked for once it is
  noticed. A tooltip (and an accessible description, which a screen
  reader reads) shows it without a new column or button; the message,
  the panel's columns and `Ctrl+C`'s rows are as before.

## Structured warnings (2026-10-31)

The transparency plan's Phase 5a: a warning names its rule, what it
found against its limit, why it matters, how to fix it and how to
override it.

- **A warning is still its text:** `Finding` subclasses `str`, so the
  checks' callers, the run's record (`run_warnings`), the exports, the
  GUI and every test see the same strings. The structure rides along for
  the views that show it, and nothing that stored or compared a warning
  had to change.
- **The rules live in one table, `engine.findings.RULES`:** a check names
  its rule by id; the text of the rule, the reason, the fix and the
  override are written once. A test fails if a rule has no check or a
  check's warning has no rule.
- **"Override" means what it can mean today:** a pre-run warning never
  blocks a run, so its override is to run as it is, or to change the
  limit's parameter. Overriding a computed value with a justification is
  Phase 5b.
- **In steps:** the pre-run checks and the command line first; the
  Problems panel and Explain next; then the run's own warnings and the
  schema's limits.

## Explain's rules; the mission sequence's settings (2026-10-31)

- **A value that cannot change a result is not a parameter:** Lambert's
  convergence tolerance looked like a rule, but in the app's use it
  decides nothing (the solver sees the same state each tick). Making it
  a parameter would offer a choice with no effect, so the model page says
  why it is not one and a test shows it, as for the landmark camera's
  focal length.
- **Caps are not parameters:** the loop and event-search limits stop a
  runaway sequence with an error; they set no result of a sequence that
  ends.
- **Explain's checks of the scenario take it optionally:** the Home
  page's template cards label orbits without a project configuration;
  they get the defaults.

## The pre-run checks' rules (2026-10-31)

- **The rules first, the structure next:** this step names each check's
  threshold as a parameter. Phase 5a's structured warnings (rule id, the
  rule, the actual value, the limit, how to fix) build on these names, in
  a step of their own, since they change what every consumer of a
  warning receives.
- **A cosine, not an angle, for the sun sensor:** the check compares a
  cosine with 0.5; an angle of 60 deg would be compared as
  cos(60 deg) = 0.5000000000000001, a different rule at the edge. The
  parameter is the cosine the code uses, and says it is 60 deg.
- **The defaults' wording kept:** a warning that read "in the first week"
  still does at the default; it says the configured length when the
  parameter is set.

## Flight software and navigation rules (2026-10-31)

- **One page for two areas:** `flight_software.*` and `navigation.*`
  share `docs/models/flight-software-and-navigation.md`, as `link.*` and
  `data_handling.*` share theirs: the page is about the onboard chain.
- **The trigger is tested on Basilisk's module:** the case drives
  `thrFiringSchmitt` with four requests and compares the on-times it
  commands, so the test shows each value changes what the thrusters do,
  not only that it was passed.
- **The filter settings are tested on the run's build:** running
  `relativeODuKF` long enough to tell 0.02 from 0.1 would take a full
  optical navigation run per case; the case checks that the run builds
  the filter with the scenario's values. The filter itself is Basilisk's.
- **What cancels is not a parameter:** the focal length cannot change a
  result, so a parameter for it would suggest a choice that has no
  effect. A test shows it cancels.

## The rest of the ROE guidance's rules (2026-10-31)

- **The physics stays in the code:** `1.5 n da` (how fast the mean
  longitude moves for a relative semi-major axis) and `3/4 n da_dot t^2`
  (its drift under a steady decay) are equations, not choices; only the
  thresholds compared with them are parameters.
- **`drag_is_significant` keeps its signature:** `fraction` is optional
  and defaults to the parameter's default, so the ROE math can be called
  without a configuration (its own tests do); the controller passes the
  scenario's value.

## The ROE guidance's rules, as parameters (2026-10-31)

- **Nine now, the rest next:** the guidance's named constants become
  parameters first. The values written inline in the drift logic (its
  slow end, the 1.25 and 1.5 bands, the 60 s earliest look-again, the
  re-plan shift) and `roe.drag_is_significant`'s half tolerance are
  listed on the model page and follow in a second step, so each step
  stays small and its tests specific.
- **Not parameters:** the burn scheduling margins (half a burn part plus
  1 s ahead, 1.5 burn parts apart), the 72-bin eclipse record and
  `follower_orbit`'s six iterations. They keep burns apart and set
  numerical resolution; they are not tuning a project would change.
- **"No derivation recorded":** the code's comments say what each rule
  does, not why its value; the parameters say so rather than give a
  reason no one wrote down.

## The mean elements' trace (2026-10-30)

- **One trace for the series, not one per sample:** every sample goes
  through the same map with the same radius and J2. What differs between
  samples is only the band each falls in, so the trace counts them.
- **The bands are constants, not parameters:** they handle the map's
  singularity (Environment and data, "Fixed rules"). The trace names
  them as `constant:`.
- **Reached from the figure that uses it:** the semi-major axis change
  carries it as a related trace (`Figure.related`), so the Calculation
  panel opens it from there.

## The power and data traces (2026-10-30)

- **Read, not recomputed:** the power is Basilisk's (`simpleBattery`),
  and the data totals are the ledger's. Their traces name the series and
  the sample, not an equation SpaceMissionStudio does not apply. Only the
  state of charge is SpaceMissionStudio's arithmetic, and its trace says
  so.
- **One place for the sample and the formula:** the dashboard's
  last-sample-at-or-before-the-cursor and the state of charge moved to
  `engine.power_state`. The dashboard and the trace use them, so the trace
  states what the card shows.
- **Not yet:** the scenario explanation's pre-run data estimates (data
  per day, memory fill time, data per pass). They are arithmetic on the
  settings and show as text in Scenario › Overview, where the Calculation
  panel does not reach yet.

## The events' traces (2026-10-30)

- **Made when asked, not kept on each event:** a run can have 10,000
  events, and the Timeline must stay instant. `events.trace_of` reads the
  run again for the one event asked about. `Event` is unchanged, so the
  regression baseline and `events.csv` (byte for byte against 1.1.0) are
  too.
- **One set of rules:** the burn and mode rules became tables
  (`_BURN_SOURCES`, `_MODE_SOURCES`) and each rule a function, used by
  extraction and by the trace alike, so the trace cannot state a
  different rule. A test finds every event again from its trace.
- **The samples either side are shown:** they bound when the event began
  and ended, which is what an engineer asks of an event from a run
  recorded every minute.
- **No `--explain` for events:** a long run has thousands; `events.csv`
  lists them, and the rule of each kind is on the models page.

## The provenance view (2026-10-30)

- **A window from the popover, not a bigger popover:** the popover stays
  the quick look the overview and History had; the full record (hundreds
  of rows with the frames and seeds) needs room, a filter and Copy.
- **A tree in fixed groups, with "Other" for the rest:** the groups follow
  what an engineer looks for (software, run, seeds, scenario, data files,
  time scales, frames, configuration). A key no group names, from a newer
  record, still shows, under Other, so nothing recorded is hidden.
- **Numbers in full (`repr`):** a provenance value is evidence, so a GM
  or a tolerance is shown as recorded, not rounded.
- **The record as `provenance.json` holds it**, the run's warnings
  included, so the window and the file agree.

## The run summary's traces (2026-10-30)

- **The card itself opens the calculation, not a button on it:** eleven
  cards with a button each would crowd the overview. A card with a trace
  takes the focus, shows a hand pointer and the tooltip "Show how this
  was computed", and answers Enter and Space as well as a click.
- **`run --explain`, not a new command:** no command reads a run's CSV
  files back, and the figures are worked out at the end of the run, so
  `run` prints them when asked. Its default output is unchanged.
- **The central body's GM says where it came from:**
  `orbit_number.central_body_mu_and_source` gives the value and its
  source together, so the trace cannot name a different GM from the one
  used.
- **Inputs that are whole series are named in the sources of the values
  read from them** (the first window's mean, the median), not given a
  value of their own: a series has no single value to show.

## The Calculation panel (2026-10-30)

- **Named "Calculation", not "Explain":** Explain (Scenario > Overview)
  already says what a scenario does. The plan's "Explain drawer" says how
  a number was computed, so its button is **Show calculation** and its
  panel **Calculation**.
- **A dock beside the Inspector, hidden until asked for:** the default
  window stays as it was; the panel opens from the number, and the
  layout's reset hides it again, as it does Problems.
- **Two lines per input, not a table:** in a side panel the shared table
  cut off the sources, the point of the panel. Each input gives its value
  and meaning, with its source under it.
- **One explanation per page:** a page sends the trace asked about first,
  with every other trace of the same calculation, so **Open** follows an
  input to its own calculation without asking the page again.
- **The Dashboard's link at the time cursor:** the panel's range and
  pointing error are the run's at the cursor (`last run:`), so it
  explains the figures on screen.
- **The window layout's version goes from 4 to 5:** a new dock; a layout
  saved before would leave it out of place.

## The link budget's traces (2026-10-30)

- **A command, not only traces:** a run's link margin is a time series,
  and a design review asks for one budget. `link-budget` gives it at the
  case that sizes the link: the longest range of a pass, at the station's
  minimum elevation. Any other range can be given.
- **The traces are built beside the breakdown, not inside it:** the
  breakdown is evaluated every step of a run, and the traces would cost
  there for nothing. `link_budget_traces` takes its values from the same
  breakdown, so the two cannot differ.
- **Boltzmann's constant stays -228.6 dBW/K/Hz,** as link budgets write it
  (10 log10 of 1.380649e-23 is -228.599). The trace says so.

## The lifetime's traces (2026-10-30)

- **A seventh source kind, `option:`**: the lifetime's drag coefficient,
  solar-activity percentile, look-ahead and deorbit perigee are the
  analysis's own settings, from the command line or the End of Life page,
  each with a parameter as its default. They are neither the scenario's
  nor a parameter's when given.
- **A decay that reaches the ground within a step re-enters there:** the
  step stays at least an orbit, which the orbit-averaged rates need. The
  re-entry time is then known to within that step, which the warning
  gives. Shorter steps near the end would change every lifetime's last
  digits; this changes only the cases that raised.

## The budget's calculation traces (2026-10-30)

The transparency plan's Phase 4a and 4c, first model.

- **The calculation writes its own trace, from the values it computes
  with:** a trace rebuilt afterwards could describe a different
  calculation than the one that ran. `tests/test_trace.py` then
  recomputes each number from its trace's inputs alone, so a trace that
  drifts from the code fails.
- **One trace type for every model** (`engine.trace`): quantity, equation,
  reference, inputs, intermediates and notes, each input with a unit and a
  source of one of six kinds (`scenario:`, `parameter:`, `constant:`,
  `last run:`, `computed:`, `trace:`). The lifetime, link and run-summary
  traces will use the same type, and the GUI's Explain drawer (4b) shows
  any of them.
- **A solver's result is traced to its inputs, not its steps:** the
  disposal burn (a bisection on the lifetime) and the drag make-up name
  the model and every input; the lifetime's own trace will show inside.
- **The baseline records the numbers, not the traces:** the traces
  restate them. They are left out of the regression fingerprint, which
  would otherwise change with every rewording, and checked by their own
  tests.
- **`--explain` is opt-in:** the default table is as it was.

## The orbit controllers' rules, as parameters (2026-10-30)

The transparency plan's Phase 3a, the first area the coverage check
found missing.

- **The controllers' internal rules are a project's, the targets already
  were:** a scenario sets each controller's deadband, thrust and
  propellant. Its decisions inside (when a firing may start, when a burn
  is not worth firing, when phasing gives up, how far a GEO burn
  reaches) are tuning a project may change for its own bus, so they are
  parameters.
- **Two values say "no derivation recorded":** the firing gate's 2.5 and
  the GEO inclination target's quarter. Their parameters say so rather
  than give a reason no one wrote down.
- **J22 and lambda22 are constants, taken from the field:** they describe
  the Earth. The run's gravity is GGM03S, so the controller plans with
  GGM03S's own degree-2 order-2 term. The old values had no recorded
  source and differ from the field's by 2.7e-5 and 0.0009 deg.
- **The ROE guidance is its own area,** next: it has about 15 rules of
  its own and its own model page to write.

## The rest of the one set of constants (2026-10-30)

The first step of the transparency plan's Phase 4: the audit's Section 4
checked against the registry before the traces are built on it.

- **The Earth's rotation is SPICE's, not astroConstants.h's:** the
  decision was Basilisk's constants because the simulation uses them. For
  the Earth's rotation the simulation uses SPICE (pck00010, or ITRF93
  where installed), and the header's `OMEGA_EARTH` is a rounded sidereal
  day, 1.2e-6 slow. That is 4.3e-4 deg a day, which GEO station keeping
  (which already had a better value) would fit as drift. The rule behind
  the decision, agreeing with the simulation, picks pck00010's rate.
- **Time from `time_system`, not a constant:** TT - UTC is not a constant
  (it was 37 leap seconds only since 2017), and the module that converts
  the scenario's epoch for the run already has ERFA's table.
- **The registry's gaps are listed, not filled in this step:** orbit
  controllers, flight software and navigation, the pre-run checks and the
  mission sequence. Each is an area of its own, a pull request each with
  its model page (`docs/models/README.md`, "Not yet covered"); the checks
  go with Phase 5a's structured warnings, which need their limits named.

## The Assumptions page (2026-10-30)

The transparency plan's Phase 3d.

- **A page of the scenario, not a dialog:** the configuration belongs to
  the scenario that names it, so the page is a node of the editor's tree.
  It shows only when chosen, which keeps the default view as it was.
- **The file is edited, not rewritten:** a project's configuration file
  carries its reasons as comments ("our tanks: 5 % measured"). Writing
  the parameters out anew would lose them, so the page changes one line at
  a time and checks that the file still reads.
- **Values are set below the table, not in it:** the selected
  parameter's details (what it controls, its source, its limits) need the
  room, and a single field with Set makes clear when the file is written.
- **The JSON view stays:** it still edits `config_file`, as before.

## One set of physical constants (2026-10-30)

The transparency plan's Phase 3c; the user's answer to the audit's
Section 10, question 2: one set, every changed number recorded.

- **Basilisk's set:** every simulated orbit uses it, so an estimate and a
  run of the same orbit agree on the Earth they describe. A more recent
  set (IAU 2012's AU, GGM03S's GM) would make the estimates disagree with
  the simulation they estimate, by more than they gain.
- **Constants, not parameters:** a project does not change the Earth. A
  study with another set edits one file, and `tests/test_constants.py`
  then shows where it departs from the simulation's.
- **Left as they are, each for a reason** (`docs/models/constants.md`):
  - the gravity files' own reference values;
  - WGS-84's ellipsoid, for geodetic latitude and height;
  - the mean elements' J2;
  - constants inside Basilisk's modules.
- **Two re-entry altitudes, kept:** they are two criteria, not one value
  twice. The run stops on the simulated altitude (100 km, now a
  parameter); the lifetime ends on the orbit-averaged perigee (120 km).
  Unifying them would make one of the two wrong.
- **The baseline is not rewritten:** the largest change in a recorded
  run output is 1.1e-10 of its scale, far below the baseline's 1e-6.
  `docs/changes.md` records it with its digits.

## The environment's data rules, as parameters (2026-10-30)

The transparency plan's Phase 3a, last area.

- **Two of the environment's rules are a project's:** MSFC's 132-month
  repeat, which AD10 sets but a project with its own solar-cycle
  assumption may change, and the TLE age warning.
- **The rest are the data's or the mathematics':**
  - **The Earth-orientation accuracy window:** NAIF states it for its
    predicted file; a project cannot make the prediction better.
  - **The mean-element bands:** the handling of the map's singularities,
    with no physical meaning to tune; they sit inside pure functions used
    by the generators, the lifetime and the runs alike.
  - **WMM's validity:** the model's release rule.
  - **The panel's stale flag:** it covers the whole app, not a scenario.

  Each is documented, with its reason, on the model page.

## The dynamics' integration and run control, as parameters (2026-10-30)

The transparency plan's Phase 3a, fifth area. The dynamics are split in
two: run control here; the environment's data rules next.

- **The tolerances are a project's to choose:** 1e-10 was chosen for long
  steps (audit E3), and a project trading accuracy for speed, or wanting
  more, now sets it. The provenance records the run's own.
- **The re-entry checks' cadence is a parameter, not the trajectory's:**
  the chunks do not change what Basilisk integrates (the same final
  position to the millimetre in every case measured), only how precisely
  the re-entry time is known.
- **Not parameters:**
  - the 100 km re-entry altitude, which Phase 3c reconciles with the
    lifetime's 120 km;
  - the long run's 90-day segments, which only have to fit Basilisk's
    104-day clock;
  - the order of the modules within a step.

## How a run's results are read, as parameters (2026-10-30)

The transparency plan's Phase 3a, fourth area: the run summary, the
events, and the overview's and dashboard's marks.

- **A run is judged by its own values:** each value is read back from the
  run's provenance, not from the configuration open now. A run kept in the
  history and shown a week later, after the project changed its file,
  still reads as it did. The dashboard reads the scenario of the run it
  shows, which carries that run's configuration.
- **The battery limit is a share of the capacity:** a limit in W*h would
  differ for every battery. 0 keeps "Battery empty"; a project with a
  depth-of-discharge limit (Section 7 lists one as missing) sets 0.3 for
  70 %. It marks the result only: Basilisk's battery still runs to 0.
  Without the scenario as run (no capacity), only an empty battery is
  marked.
- **Not parameters:**
  - an eclipse is any sunlight below 1 (a definition, not a choice);
  - a pass is `has_access` on (the station's elevation mask, a scenario
    input, decides it);
  - unit conversions.

## The link's and data handling's rules as parameters (2026-10-30)

The transparency plan's Phase 3a, third area.

- **A required margin, at 0 dB:** the link closes at a margin of at
  least `link.required_margin_db`. The default keeps today's 0 dB, so no
  number changes; a project that requires 3 dB sets it. The audit asked
  for one (Section 7 and Appendix B: "no required-margin policy").
- **One rule wherever the link is judged:** the simulated downlink, the
  Vizard status, the dashboard and the overview card use the same
  `link_budget.link_closes`, so they cannot disagree. A run shown in the
  overview is judged by the value it was run with, read from its
  provenance, not by the configuration open now.
- **Only the "fixed" pattern's loss is a parameter:** the patch and the
  gain table take their shape from the antenna's own inputs, which are
  the scenario's. The 0.05° grid of the reported beamwidth is numerical
  and stays as it is, documented.
- **Constants stay constants:** c, Boltzmann's constant and Basilisk's
  solar flux are not engineering choices. Phase 3c gathers the physical
  constants; the solar flux and the AU are in Basilisk's C++ modules,
  which this tool does not change.
- **Power has no parameter:** every value of the power model is the
  scenario's (panel, battery, loads) or Basilisk's. Its page documents
  the model instead.
- **GUI starting values of new spacecraft groups wait:** the panel
  efficiency 0.29 and the other values a new group starts with are
  scenario defaults, saved in the file once set; they are the scenario
  defaults' area, not a rule's.

## The lifetime's rules as parameters (2026-10-30)

The transparency plan's Phase 3a, second area.

- **The estimate's defaults are parameters:** the drag coefficient,
  percentile, horizon and deorbit perigee that `lifetime` and the End of
  Life page start from are what a project most often wants as its own.
  The CLI's options default to unset and take them per scenario. The page
  sets its controls to them when they change, and not on every edit,
  which would undo the user's own choices.
- **The input limit stays a limit:** `MAX_HORIZON_YEARS` (100 years) bounds
  what the estimate accepts; it is not an assumption of the model.
- **Two re-entry altitudes, kept for now:** the lifetime's 120 km is a
  parameter; the run's 100 km is not yet. Phase 3c reconciles them, as a
  recorded change of numbers.
- **Choices, not only limits:** a percentile parameter takes only MSFC's
  95, 50 and 5, the only ones a forecast can be resolved at. The budget's
  two percentiles, merged with limits 5 to 95, accepted 60 and failed at
  run time; a value outside the choices is now refused when the file is
  read.
- **A GUI default's test is the page's:** the deorbit perigee acts only on
  the End of Life page, so its case is a test of that page, which the
  registry's guard test names.

## The parameter registry and project configuration (2026-10-30)

The transparency plan's Phase 3a and 3b (`docs/transparency_audit.md` 9.2),
for the first area, the propellant budget; Section 10.1 decided YAML.

- **One declaration per parameter:** `config/parameters.py` declares
  each with its name, default, unit, what it controls, source, rationale
  and limits. The code reads the value in effect (`registry.value`); the
  module constants are gone, so there is no second copy to drift. Earth's
  GM and radius stay constants until Phase 3c chooses one set.
- **Named, never found:** a scenario names its file (`config_file`). A
  configuration file lying in the folder changes nothing unless a
  scenario names it, so no result depends on a file nobody chose.
- **Read where the scenario is loaded, carried with it:** the file is read
  by `load_scenario` and by the GUI editor's `to_scenario()`, both of which
  know the scenario's folder, into `Scenario.configuration`. That field is
  never saved (`init=False`, dropped from `to_dict`), never compared, and
  left out of the scenario's hash. It travels with the scenario object
  into Monte Carlo workers (pickled), long-run segments (copied) and the
  altitude trade's processes; a context variable would not survive a
  Windows `spawn`.
- **The hash and the record:** `config_file` is written only when set,
  so every scenario without one saves, and hashes, exactly as before. When
  set, the scenario's hash covers the name, not the file's values; the run's provenance records the
  file's SHA-256 and each value it changes, with its default. A bundle
  copies the file. Two runs of one scenario with different files share a
  scenario hash and differ in `configuration`.
- **Refused, not ignored:** a file that cannot be read, a name the
  registry does not know, or a value outside a parameter's limits makes
  the scenario invalid, naming the file and the parameter. A relative
  `config_file` in a scenario not saved yet is refused, not read from the
  working folder.
- **The defaults file, commented out:** `config/defaults.yaml` is
  generated from the registry and lists every parameter with its default,
  unit, source and limits, each line commented. A copy changes nothing
  until a line is uncommented, so starting a project file cannot change
  a result by accident.
- **Labels follow the values:** the budget's margin labels and notes ("1%
  of tank", "x4 count") are worked out from the values in effect, so a
  changed margin is never labelled with the default. At the defaults they
  read as before, character for character.
- **A test sets each parameter:** `test_config.py` sets each budget
  parameter and checks that what it controls changes, and fails when a
  parameter is declared without such a case (the plan's 9.4).
- **PyYAML declared:** it already shipped with Basilisk's `bsk[all]`
  (6.0.3 in the installers); it is now a core dependency, as the
  configuration needs it whatever Basilisk pulls in.

## Reproduction bundles (2026-10-29)

The transparency plan's Phase 2h (`docs/transparency_audit.md` 9.2;
definition of done: "reproduce a colleague's result from an exported
file").

- **A run folder, extended:** a bundle is the folder `run --out-dir`
  already writes (results, provenance, scenario as run), with `inputs/` and
  `bundle.json`. Copying the files at once is what makes a folder that
  can travel. `--bundle` is opt-in, as a model's meshes can be large.
- **What is copied:** the files the scenario refers to, and the
  space-weather files the run read, because for the `"bundled"` source they
  depend on the computer (the shipped file or a newer download). The
  installed reference data is not: `de430.bsp` is 114 MB, and its hash in
  `provenance.json` is enough to say whether a computer has the same.
- **The scenario's hash is checked before its paths are changed:** the
  scenario as run is checked against `scenario_sha256`; only then are its
  references pointed at the bundle's copies, and each substitution is
  reported. The copies' SHA-256 are checked against the manifest. So the
  new run is the same scenario on the same file contents, at other paths.
- **Compared as written:** both runs' series are compared from their CSV
  files, 9 significant digits each, column by column, as a fraction of the
  series' largest magnitude (its value columns'; the time column's own:
  2026-11-03, a vector's near-zero component had failed on its noise). The default 1e-6 is the regression
  baseline's general rule, found to hold for well-conditioned outputs
  across computers (3.8e-7 measured). Like that rule, it does not hold for
  a noisy sensor across C++ standard libraries, and the report says when
  the platform differs.
- **A verdict and the reasons:** the exit code is 0 or 5 on the series
  alone, and the report lists the versions, platform, reference-data files
  and event counts that differ, for the reader to judge. A different
  Basilisk version is reported, not refused.

## The effective configuration (2026-10-29)

The transparency plan's Phase 2c (`docs/transparency_audit.md` 9.2; gaps C
(a) and (h), 4.2 "Engine defaults behind open `params`", 5 "Silent
migrations").

- **Noted where the engine reads, not listed beside it:** each open
  `params` dictionary is wrapped at build time in a `RecordedParams` that
  notes the keys read and missing, with the default the reader passed. A
  separate list of the 36 defaults would be a second copy free to drift
  from the code. The note is of what this run read: a key that only one
  mode reads appears only when that mode runs.
- **In place, after validation:** the dictionaries are wrapped in the
  scenario being run, after `validate()`, so only the engine's reads are
  noted. The service does not copy its scenario: the mission engine and
  Monte Carlo share it. Every caller hands the service a scenario of its
  own (the GUI's `to_scenario()`, a loaded file, a segment's copy), so no
  editor holds the dictionaries replaced. A `RecordedParams` is still a
  `dict` with the same items: equal to one, saved and pickled as one.
- **`None` kept, and explained:** a default of `None` means the engine
  sets nothing and the Basilisk module keeps its own value. The record
  says so (`effective_config_note`) rather than leaving the key out. The
  Basilisk value itself is not read back; for the devices it is.
- **Devices read back from Basilisk:** a named wheel or thruster takes its
  values from Basilisk's factory. They are read from the devices the
  factory made, in Basilisk's SI units, not looked up in its source, so
  the record is what the simulation flew.
- **Migrations from the file, beside its hash:** loading an older file
  changes values (a v1 `"celestrak"` source becomes `"bundled"`). The
  changes are worked out from the file's bytes with the file's hash
  (`output_provenance.scenario_file_record`), so they are recorded exactly
  when the file is: by `run`, and by the GUI for a run of an unchanged
  file. `validate` prints them.

## The records of a lifetime, a budget, a batch and a SIL run (2026-10-29)

The transparency plan's Phase 2g (`docs/transparency_audit.md` 9.2, gap 8):
the outputs that are not a run's.

- **A file on request, the printout unchanged:** `lifetime` and `budget`
  print as before, and `--out FILE.json` writes the record. Scripts that
  read the printout keep working, and the record has room for what a
  table cannot hold: the decay curve, the rules, the data files.
- **What the code used, named as in the code:** a record's `model` gives
  the values that are not in the scenario file under their names in the
  code (`REENTRY_ALTITUDE_KM`, `CAM_COUNT_FACTOR`, ...), so a reader can
  find each one. They stay constants for now; the parameter registry
  (Phase 3) is where they become editable.
- **What the decay used, kept on the result:** `EndOfLife` keeps the area,
  drag coefficient and space-weather files it used, and `Budget` the files
  its drag estimates read. Working them out again for the export would be
  a second copy of the rule, free to drift from the first.
- **The baseline leaves the data files out:** they are paths, sizes and
  hashes of this computer's files, as the run provenance's `data_files`
  already were. The area and drag coefficient are numbers of the result
  and are compared.
- **A batch's record is built after the batch:** the nominal run is built
  but not run (`SimulationService.nominal_provenance`, 0.2 s for template
  25), after `executeSimulations`, because the Controller forks its
  workers from this process, and a Basilisk simulation left over before
  that can hang them. It is written by `run_monte_carlo` itself, so the
  CLI and the GUI's child process write the same record.
- **No seeds in a batch's record:** Basilisk's Controller draws each run's
  seeds and writes them to its `run<N>.json`, and those are the ones used
  (`assign_rng_seeds` keeps a seed already set). The nominal run's seeds
  would be seeds no run used, so the record says where the real ones are.
- **The SIL report records its run:** the run flown in SIL is a copy of the
  scenario without its Mission Sequence or Monte Carlo, so the report keeps
  both hashes: the scenario's at the top and the run's under `run`.
- **Not yet in the GUI:** the End of Life page has no export, and the
  Budget page copies its table with the scenario lines. Their exports
  belong to Phase 9a (open data), which will reuse these records.

## The run record (2026-10-29)

The transparency plan's Phase 2a, 2b, 2d and 2f (`docs/transparency_audit.md`
9.2): what a colleague needs to re-run a result.

- **The scenario as run, not only its hash:** `run` writes
  `scenario_as_run.json`, the migrated scenario as the app saves it. Its
  canonical JSON hashes to `scenario_sha256`, so the file and the record
  check each other. The GUI's exports do not write it yet: the
  reproduction bundle (Phase 2h) will cover the GUI.
- **Both hashes:** `scenario_sha256` (the scenario as run, after migration)
  and `scenario_file_sha256` (the bytes given). Two files that differ only
  in layout, or an old file and its migrated form, share the first and not
  the second. The GUI records the file only when the run starts from it
  unchanged; after an edit the file is not what ran, and an empty field is
  more honest than a stale hash.
- **Large files hashed once:** hashing `de430.bsp` took 8.2 s on this
  computer. A file over 32 MB is hashed on first use and its hash kept in
  `~/.cache/SpaceMissionStudio/file_hashes.json`, keyed by path, size and
  modification time, as git's index trusts a file; the record says
  `sha256_cached`. A file changed in place with its size and time kept
  would not be noticed: that is the assumption made.
- **Installed kernels re-hashed:** an Earth orientation or small-body
  kernel was trusted on its install manifest. It is now hashed at run time
  (under 32 MB each, the Eros SPK about 5 MB) and a mismatch is a run
  warning, not an error: the run still uses the file, and says so.
- **Warnings in the record, not in the run record:** `run_warnings` is
  added to the exported `provenance.json` and the Timeline and Output
  sidecars, not to `RunProvenance`: the warnings are what the run found,
  the provenance how it was made. Plot images keep the record without
  them.

## GUI defects of the transparency audit (2026-10-29)

The transparency plan's Phase 1b for the GUI (`docs/transparency_audit.md`
3.4, 3.7, 3.8, 3.9, 3.10, 3.12).

- **3.4, shown not changed:** the inertia scaling of the default gains is
  kept (the unscaled gains diverge for small spacecraft, HISTORY.md); the
  form shows the scaled values and the line above it the derivation. The
  defaults and their scaling moved to `engine.control_gains`, which needs no
  Basilisk, so the GUI computes them as the engine does instead of keeping
  a copy.
- **3.7, no spread rather than a guessed one:** a new dispersion starts
  at the spacecraft's own value with zero width. A percentage would be an
  assumption nobody made; zero width disperses nothing until the user sets
  a spread, and the note says so.
- **3.9, the schema's default wins:** the GUI now takes a new station's
  defaults from `GroundStationConfig`, so the receive gain is 0 dBi in
  both. Changing the schema to 45 dBi instead would change every scenario
  file written without the field; the templates that use a link set their
  own gain (35 dBi or 0 dBi).

## Engine and command-line defects (2026-10-29)

The transparency plan's Phase 1b (`docs/transparency_audit.md` 3.1-3.3,
3.5, 3.6, 3.11, 3.13 and 3.14); the GUI and default defects (3.4, 3.7-3.10,
3.12) follow in their own change.

- **The run keeps its central body and GM** (`central_body`,
  `central_body_mu_m3_s2` in the provenance): the orbit-number axis and the
  mean semi-major axis change take the GM from the run itself, not from a
  constant. A record written before (no GM) falls back to the body its
  inertial frame names, and to Earth's GM when that is Earth or unknown, so
  every Earth run reads as before.
- **Exit status 5 for a check that ran and did not pass** (`fsw-status`,
  `sil --max-error`): they returned 2, which ICD-02 gives a missing
  component or a usage error, so a script could not tell "stale export"
  from "no Basilisk". A new status was chosen over reusing 1 (an input
  error) because the input was fine. `monte-carlo` with a failed run
  returns 3 (a run failed), not 4 (an internal error), and `kernels-status`
  with a kernel missing returns 2 (a missing component), not 1.
- **The predicted Earth orientation note reaches the run's warnings:** it
  was shown in the Explain tab only. No reason was recorded for keeping it
  out of the run (#124 added the filter with the coverage notes), and a
  run that uses predicted values has a larger Earth-fixed error, which the
  user should see with the results.
- **A check that fails says so:** the pre-run and plausibility checks
  dropped an exception without a word, so a check that could not run looked
  passed. It is now one line, `check not run: <name> (<error>)`, and the
  traceback goes to the log; the checks still never raise.
- **A stop epoch counts TDB seconds:** the simulation clock counts TDB
  seconds since the epoch, so the time to a stop epoch is now the TDB time
  between the two, leap seconds included (`time_system.tdb_seconds_between`).
- **A split run's provenance is the whole run's:** the scenario hash of the
  file as given (not of segment 0's copy), every segment's seeds, and the
  real space-weather file, with the whole-span file built from it kept as
  `space_weather_resolved`.

## Regression baseline (2026-10-29)

The transparency plan's Phase 1a (`docs/transparency_audit.md` 9.2).

- **Fingerprints, not whole outputs:** each column of each series is kept
  as its first, last, least, greatest and mean value and 11 evenly spaced
  samples. 1.4 MB for 31 templates, where the full CSVs are hundreds of MB,
  and a change anywhere in a column moves at least its mean.
- **Runs capped at 6 hours of simulated time:** the full templates take
  about 20 minutes one after another; capped, the baseline takes 8 min 57 s
  here, 2 min 54 s on 8 test workers. A Mission Sequence runs in full
  (at most 14.4 h), since its steps set the length.
- **Compared within what two computers disagree on, rule by rule**
  (`tests/golden_capture.py`, "How numbers are compared"). A first
  tolerance of 1e-9 of each quantity's scale held here (two runs gave
  identical fingerprints) but failed on CI: 22 templates on Linux, all 31
  on Windows. CI's two Linux runs agreed with each other byte for byte;
  every difference was traced:
  - last bits amplified by ill-conditioned quantities: the angles of a
    circular orbit (an arccos near 1 gives 0 or 2^-26 = 1.5e-8 rad), the
    eccentricity of a circular orbit (2e-15), a mean semi-major axis
    change (a difference of two means of 7000 km), the relative orbit
    elements made from those angles (0.1 m);
  - angles wrapping at 2*pi (a RAAN of 0 against 6.283185);
  - sensor noise: Basilisk's GaussMarkov draws from
    `std::normal_distribution`, whose algorithm each C++ standard library
    chooses, so Windows (MSVC) and Linux draw different noise from the same
    seed, and a spacecraft that closes its attitude loop through its
    sensors carries it into its wheels (4.8e-6 of scale);
  - recorder seed keys spelled by the compiler (a defect, fixed below).

  The rules: 1e-6 of the quantity's scale (well-conditioned outputs
  differed by at most 3.8e-7); absolute floors by unit, about ten times the
  largest difference measured (1e-6 rad, 1e-12 for eccentricity, 1 m for
  relative orbit elements); wrapping angles modulo 2*pi, first, last and
  samples only; a sensor output from another standard library by its
  count only. Every CI difference was replayed through these rules: none
  is reported, and CI's Linux jobs passed.
- **Off the recording platform, a coarse check (1 %):** the second Windows
  run found template 21's magnetorquer and wheel outputs 7.6e-4 of scale
  away, where the first Windows run had matched them within 1e-9. Each
  commit gave the same values on both of its Windows runs, so Windows
  repeats itself per commit; the only engine change between the two
  commits was the recorder seed names, and on Linux changing every
  recorder seed, or running all 30 other templates first in the same
  process, leaves template 21 bit-identical. **The cause was not found.**
  A switching controller (momentum dumping) amplifies any last-bit
  difference, so no small bound can be given. On another C++ standard
  library every number is therefore held to 1e-2 of its scale; texts,
  counts, events and warnings still match exactly. The fine check is
  Linux's, where the baseline is written and the developers and CI run it.
- **What this costs:** a change smaller than 1e-6 of a quantity's scale is
  not caught on Linux (a 1.5e-8 change of Earth's GM moves a 6-hour LEO
  position by about 2e-7 of its scale), nor one under 1 % on Windows. A
  Linux computer whose math library rounds differently could in principle
  also shift template 21's switches; none has so far (this computer and
  CI's Linux runners).
- **Recorder seed keys the same on every platform** (`engine.seeds.model_key`):
  Basilisk names a recorder after the message type as the compiler spells
  it ("Rec:SCStatesMsg" with GCC, "Rec:class <struct SCStatesMsg" with
  MSVC), so the provenance listed different keys on Windows. Recorders draw
  no random numbers: no result changes.
- **Isolated as every test is:** the capture runs in a home of its own (no
  downloaded space weather, no installed Earth orientation files), so the
  update script and the test compute the same thing.
- **Budgets with an Isp of 220 s on templates 22 and 26** as well:
  26 of the 31 templates have no orbit thruster, so their budget is
  refused; the refusal is recorded, and these two also exercise the
  drag-driven budget.
- **`docs/changes.md` starts empty:** the baseline changes no number.

## Transparency plan (2026-10-29)

The user's answers to `docs/transparency_audit.md` Section 10, recorded there in 10.1.

- **YAML for configuration:** comments and units can sit next to each value; PyYAML already
  ships in the installers.
- **One set of constants, with each changed number recorded:** today three sets of Earth
  constants and two solar fluxes give slightly different numbers in different views.
- **Change history in a sidecar file:** the scenario stays a clean input for version control.
- **Author from Settings, defaulting to the operating-system user name:** the audit gave no
  recommendation here. This reading works without setup and can be corrected by the user.
- **Defect 3.4:** the GUI shows the gains applied after inertia scaling. The scaling is kept,
  because the unscaled gains diverge for small spacecraft (HISTORY.md).

## Temporary folders and refusals of the wrong shape (2026-10-29)

The audit's R14 and a note under R5.

- **Removed when their process has ended, not only at exit:** the audit
  proposed `atexit`, but the page folders already went at a normal exit
  (`TemporaryDirectory`) and the icons' folder, which used `atexit`,
  leaked with them: what leaks is a killed or crashed process, which runs
  no exit code. So each name carries the process id, and the next start
  removes the folders of processes that have ended. A process that cannot
  be checked counts as running: a folder in use is never removed.
- **The old names, after a day:** a folder named before this change
  cannot be traced to its process; it is removed once it has not changed
  for a day, as only a session of the old version still running could
  use it.
- **At GUI start, in the background:** the GUI makes all the page folders;
  1014 folders took 10.4 s to remove here, so a thread does it. The CLI
  makes only Vizard's folder, removed at exit; a crashed CLI run's is
  removed at the next GUI start.
- **Coverage of Monte Carlo's workers, set in `pyproject.toml`:** the
  audit read `cli.py`'s 74 % as CLI tests in unmeasured subprocesses.
  They call `cli.main` in the test process; what went unmeasured is Monte
  Carlo's `multiprocessing` workers. Measuring them costs no time (9 min
  41 s against 10 min 18 s) and needs `branch` and `source` in the
  configuration, or the processes' data cannot be combined (the first try
  failed so). Coverage's `patch = ["subprocess"]` adds 3 lines more but
  also starts coverage in pytest-xdist's workers: 6 data files were left
  after the run, one half-written, which a later local run would try to
  combine. The missing CLI tests are a separate change.
- **Refusals keep "malformed scenario structure":** the SUM's message
  table, the JSON view and scripts read it; the part in brackets now says
  where and what instead of Python's own message.

## Output folder and input limits (2026-10-29)

The audit's R7, R8 and R9.

- **A used output folder is named, not refused:** the audit offered
  refusing a non-empty folder unless `--overwrite` is given, or removing
  the files of the previous `provenance.json`. `--out-dir` defaults to
  `results`, so refusing would break every second run of a script that
  never set it; and `provenance.json` does not list the files a run wrote,
  so nothing says which old files are safe to delete. `run` therefore
  writes as before and ends with a `WARNING` naming the files it did not
  write.
- **The output folder is probed, not only created:** `mkdir` succeeds on
  a folder that exists but is read-only; a temporary file written and
  removed in it is the check that matches what the run will do.
- **Limits far above any real scenario:** the templates have at most 6
  spacecraft, files of at most 27 KB, steps of at least 0.1 s and names of
  at most 11 characters. The limits (1000 spacecraft, 20 MB, 0.001 s, 64
  characters, a description of 100 000 characters) only stop a mistyped
  or damaged input; 0.001 s is the GUI's own least step. A file over the
  limit is refused after reading one byte more than the limit, never
  whole.
- **500 MB for a CCSDS message:** a long, finely sampled OEM is
  legitimately large, so the limit is far above a scenario's.

## Parser, look-ahead and exit codes (2026-10-29)

The audit's R5, R6 and R13.

- **A new exit status, 4, for an internal error:** 1 means invalid input
  in ICD-02 and 3 a failed run; a fault in the tool itself is neither,
  and a script deciding whether to retry or fix its file needs to tell
  them apart. The traceback goes to the log file only (its DEBUG level),
  so the terminal shows one line; without a log file it is printed.
- **`--max-years` refused by argparse (status 2):** the same as every
  other bounded option (`--oem-stride 0`, `--altitudes`); the audit asked
  for 1, but ICD-02 gives 2 to a usage error, which this is.
- **100 years, the GUI's limit:** the engine and the CLI now share it;
  the 25-year guideline needs far less, and past 100 years the solar
  cycle forecast only repeats.

## Room for results at 1280 x 720 (2026-10-28)

The audit's G8: "Inspect fields only; collapse the Inspector on small
windows; open Problems on errors only."

- **By the screen, not the window:** the window opens at 1400 x 850, so a
  rule on the window's own width would hide the Inspector on every
  screen. A screen narrower than 1600 px is where the window cannot be
  wider; there the Inspector starts hidden.
- **Only for a new layout:** a layout the app kept (the window's or a
  project's) is applied as it was, so nobody loses a panel they chose to
  keep. Reset Layout gives the new window's panels.
- **An edit's first error opens Problems, nothing else:** the blank
  scenario opens with an error (no spacecraft yet), and opening the panel
  for it, or for a file opened with one, would undo the room it gives. A second error,
  or a warning, only adds to the counts in the status bar and the top
  bar; a panel the user closed stays closed until the scenario is valid
  again. A run that cannot start still opens it.
- **Fields only, and a box's own line edit is its box:** the Inspector
  describes a value: its range and help. A button or a tab has neither,
  so it shows the empty state rather than dashes.

## Control borders at 3:1 (2026-10-28)

The audit's G7: "A control-border token of at least 3:1, added to
CONTRAST_PAIRS."

- **A new token, not a darker border.strong:** border.strong also draws
  panels, toasts and buttons, where it separates surfaces (the design
  rules' "very few lines"); a field or a check box is identified by its
  border, a button by its label.
- **text.primary over the surface, the least share that passes:** the
  same derivation as the other tokens; 51 % light and 42 % dark give
  3.08:1 at worst (on bg.hover), so the borders stay as quiet as the rule
  allows.
- **Disabled controls keep border.subtle:** WCAG 1.4.11 exempts inactive
  components, and the fainter border says that they are.

## A Monte Carlo batch can be cancelled (2026-10-28)

The audit's G3: "Terminate the child process, keep finished cases, offer
'Cancel and close'."

- **The child ends its own processes, then itself:** Basilisk's
  Controller has no way to stop part way, and it starts a pool, a data
  writer and a manager from the batch's child; terminating the child
  alone would leave them running (on Windows, nothing would end them).
  A thread in the child waits for a cancel event and ends every process
  it started; the GUI terminates the child only if that takes over 15 s.
- **The runs finished are summarized by a second, short child:** the run
  files are pickles, read only by the kind of process that had them
  written (security analysis S-04), as the batch does at its end. A file
  cut short by the cancel is skipped. Runs not finished are not listed as
  failed: they were stopped.
- **Closing asks, Keep running the default:** a batch can be hours of
  work; closing by accident must not end it.

## Exports off the GUI thread (2026-10-28)

The audit's G2: "Move them to a worker, as the flight software export
already does."

- **A worker per export, the files only:** the folder dialog and the
  plots' rendering (in the page) stay where they are; what took the time
  was decoding the images and writing the files.
- **Cancel between files, not inside one:** a file is never left half
  written; the ones written stay, and the message says how many.
- **What the files hold is taken when the export starts:** the shown
  plots, their series and the run's provenance, so a new run arriving
  meanwhile does not mix into it.
- **Progress beside the buttons, not in the status bar:** the status bar's
  job strip is the run's; an export is the Results page's own.
- **The window waits for an export when it closes** (seconds at most),
  as it does for the reference data read.

## Monte Carlo off, said before Run (2026-10-28)

The audit's G5: "Let the mode decide, or show an inline 'Enable' banner
before the click."

- **The banner, not the mode deciding:** Scenario > Monte Carlo > Enabled
  is saved in the scenario (a file can carry its dispersions, off, for a
  later batch), and the run mode is not; letting the mode switch it would
  change the file by picking a mode. Enable stays one click, on the Run
  page, and goes to the page where the batch still needs its dispersions.
- **Run is not disabled:** it still says why, as before, for a click made
  anyway (from the toolbar or Ctrl+R, where the note is not seen).

## The run's length with a Mission Sequence (2026-10-28)

The audit's G4: "Say so on the Duration field; make Overview reflect the
sequence."

- **From the steps, without running:** durations add up, an epoch stop
  ends at its epoch; an event stop, or an if/while with a propagate in
  it, ends only when it runs, so it is counted ("+ 2 event or condition
  stops") rather than guessed.
- **Passes over the sequence when it is known,** else over the Duration,
  said so: predicting where an event stop ends would need the run.
- **The Duration field is kept:** it still sets how far the space
  weather and the checks reach, which the note says.

## Space weather past the Duration (2026-10-28)

Found while checking the audit's G4 (the Duration does not limit a run
with a Mission Sequence).

- **Refuse, not extend:** the length of a sequence with event stops or
  loops is not known before it runs, so the loaded span cannot be sized
  to it; a run that would leave it stops, as one past the Earth
  orientation files already does (R1). The message says what to set.
- **An event search is checked where it stopped:** checked at its bound
  (10 x the Duration, at least 10 days), almost every search with drag
  would be refused though it stops long before; where it stopped is what
  used the data. In the CLI's unchunked search that is after the step, so
  its results are not kept; the GUI's search runs in chunks, each checked
  before it runs.

## GUI fixes from the audit, batch 1 (2026-10-28)

- **G6, Save as the default button:** what most editors do; Enter keeps
  the work. Qt's standard buttons, so the platform names them (Save,
  Discard, Cancel; "Don't Save" on macOS styles).
- **G10, Retry in the panel, a note in the status bar:** the status bar
  button already opens the panel; a second Retry there would be one more
  control for a rare failure.
- **G9, not changed:** Spacecraft › Edit in the main window already opens
  the spacecraft's page in the tree (set since U-01); the modal dialog
  the review cited is the list's fallback when it has no page to open,
  used only by its own tests.

## Dependency security (2026-10-28)

The audit's "next" row for R10 to R12: "Update Pillow and certifi;
pip-audit in CI; pin CI tools; tests required on the release tag; fix
Debian copyright" (testing 3.11 and 3.13 no longer applies: 2.0.0 needs
3.14).

- **pillow kept at 12.2.0, its advisories listed:** bsk 2.12.0 requires
  pillow <= 12.2.0, so pip cannot install 13.0.0 (the first without them)
  with the qualified Basilisk, and installing it against Basilisk's own
  requirement is not this project's to do. The 52 advisories are in
  `packaging/audit-exceptions.txt`, each by ID and for pillow 12.2.0
  only; any other advisory still fails CI, and a test fails if pillow
  moves while the list stays (K-25).
- **pip-audit on the pin files, `--no-deps`:** they list every package
  exactly, so the audit sees what the installers ship, not what a runner
  happens to resolve. In the `test` job (required), after the tests and run
  whatever happened before them (`if: always()`), so a new advisory fails
  the job without hiding the test results.
- **The dev tools in their own file:** `constraints.txt` stays the set
  the installers ship; `constraints-dev.txt` holds the tools and what
  they need, resolved against it.
- **Tests on the tag by calling the main workflow** (`workflow_call`,
  with the tag as `ref`): the same jobs as every pull request, with
  nothing to keep in step; `attach` needs them.
- **Copyright by part, last match wins:** the format's own rule; a test
  resolves sample paths of each part to their licence.

## Random seeds (2026-10-28)

The audit's E5: "Derive one seed per sensor from scenario, spacecraft,
sensor and segment; record the seeds in provenance."

- **One scenario seed, `sim_settings.seed` (default 0):** a user can ask
  for another realisation of the noise; the same file still gives the
  same run. Optional with a default, so older files load unchanged.
- **Every model, by name, after the build:** the seeds are set on every
  model still on Basilisk's default, by its ModelTag (the spacecraft and
  sensor names), not in each sensor builder, so a noisy module added
  later is covered too. Seeds set on purpose (a navigation error's own,
  Monte Carlo's) are kept.
- **SHA-256 of the scenario seed and the name:** independent of the order
  the models are built in, and the same on every platform.
- **0 to 2**31 - 1:** what the GUI's spin box holds; Basilisk's RNGSeed is
  32-bit.
- **Monte Carlo batches not changed (K-24):** Basilisk's controller seeds
  each run from its run number; changing that means changing Basilisk.

## The integrator's tolerances (2026-10-28)

The audit's E3: "Set tolerances (about 1e-10 relative) or expose them;
warn above about 60 s; record both in provenance."

- **Fixed values, not a scenario field:** relative 1e-10, absolute 1e-8
  (Basilisk's default). One measured setting serves every template, and
  a new field would change the scenario format for a value nobody has
  needed to change. Provenance records both.
- **Absolute 1e-8 kept:** 1e-10 changed nothing measurable (300 s: 11.3
  against 11.4 m).
- **A warning above 60 s, not a refusal:** under 2 cm after a day at
  60 s, 0.9 m at 120 s; a long step can be a deliberate quick look.
- **Template 17's description corrected, not its scenario:** its fuel
  use was the integrator's error; the scenario was right.

## Python 3.14 only (2026-10-27)

The user: "Drop support for every Python version older than 3.14. The
project should target Python 3.14+ only, everywhere", with three answers:
SpaceMissionStudio only (Basilisk's own packaging and workflows are the
framework's), after the open PRs merged, released as 2.0.0.

- **3.14, not "3.14 and newer" in CI:** Basilisk 2.12.0 and PySide6 6.11
  declare `<3.15`; there is no newer Python the tool installs on.
- **The installers' Python:** CPython 3.14.8 from the same
  python-build-standalone release (20261013) as 3.11.17 was, with the
  digests from that release's `SHA256SUMS` (whose 3.11.17 lines match the
  digests pinned before).
- **sgp4 without its C extension:** no sgp4 release has a 3.14 wheel, so
  pip installs its pure-Python form: the same SGP4 algorithm, slower; the
  TLE tests pass.
- **`from __future__ import annotations` kept:** removing it changes when
  annotations are evaluated (PEP 649), which `schema.scenario`'s type
  check reads; it is not an old-version shim.
- **ruff's upgrade rules once, not in the lint set:** `ruff check --select
  UP --fix` rewrote 1717 places; the leftovers it cannot fix safely stay
  (two `%` formats, one is a JavaScript string; a `Union` alias of Qt
  classes). UP is not added to the configured rules.
- **Records:** requirement and plan documents say 3.14 from today; the
  verification records (SVR, measurements, SRelD of 1.3.1) keep what was
  tested then.

## Generators by mean elements; a continuous map (2026-10-27)

The user: "Merge them all, continue as per your recommendations" (the
audit's E4). It changes the orbits the Walker and phasing generators
write, when the run models J2.

- **Mean elements only when the run has J2:** with point-mass gravity
  (the default) osculating and mean elements are the same, and mapping
  with J2 would put the satellites off by the short-period terms. So the
  generators take `j2` from `constellation.simulated_j2(central_body,
  degree)`: the body's J2 for degree 2 or more, else 0 (the pattern is
  written as before).
- **Placed like the ROE follower:** `mean_elements.osculating_from_mean`
  maps mean to osculating and corrects until mapping back gives the mean
  elements, as `roe_formation.follower_orbit` does, but in equinoctial
  elements (with the retrograde factor), which stay defined for circular
  and equatorial orbits.
- **A blend, not the nearer edge:** placing two satellites needs the map
  to be consistent on both sides of 63.435 deg. With the nearer edge the
  chief (just above) and the follower's mean elements (just below) used
  different edges: 224 m of semi-major axis, a follower 30 km off in a
  day. Blending the two edges' maps by distance keeps it continuous, and
  is closer to the orbit average (0.014 km of perigee for the 600 km
  orbit, was 0.4; the 300 km lifetime 34.82 days against the run's 34.82,
  was 34.46). It costs two Basilisk map calls in the band.
- **An equatorial band:** `clMeanOscMap` divides by `tan i` (an error at
  0 deg). Below 1 deg (above 179) it is evaluated at 1 deg (179) and the
  inclination carried across, turning node and perigee by 180 deg when
  that crosses 0.
- **Templates 04 and 05 unchanged:** regenerating them changes their
  stored orbits and documented results (template 05 holds 50 km within
  5 km); that is a separate change.

## Earth orientation files only for the runs they cover (2026-10-27)

The user: "Continue as per your recommendations" (the audit's critical
findings first).

- **The coverage from the file itself:** `pck_coverage` reads the DAF
  summary records of a binary PCK (the start and end time of each
  segment) without SPICE; a file it cannot read, or whose segments point
  past its end (a truncated download), counts as covering nothing. Read
  once per file version (0.15 ms; the checks while editing ask on every
  edit).
- **All or nothing per run:** the files are loaded when together they
  cover the whole run (`covering`); otherwise none is, and the run uses
  IAU_EARTH, as with no files installed, saying why. Loading them for
  part of a run would end it in SPICE at the first uncovered step.
- **A Mission Sequence's end is not known in advance:** every stop time
  is checked against the end of the files' coverage
  (`SimulationService.check_stop_time`, called before each
  `ConfigureStopTime` in the service and the mission engine) and refused
  with a message past it.
- **Not SPICE's RETURN error action:** with it a lookup outside the files
  would give a run silently wrong frames, which is worse than stopping.
- **Kept for later:** `earth-orientation --import` still checks only the
  header; such a file is now never loaded (it covers nothing), but the
  import could refuse it. Its tests use header-only fake files, so this
  waits for a change of its own.

## A template is a source, not a file to save over (2026-10-27)

The user: "Continue as per your recommendations" (the audit's critical
findings first).

- **Guarded at the save, not at the open:** a template opened from Home
  stays the scenario's current path, so the top bar's "template 22", the
  layout kept per scenario, the Monte Carlo archive folder and the folder
  relative mesh paths resolve against all stay as they are. **Save** on
  a template goes to **Save As** instead, and **Save As** refuses the
  templates folder (`_is_template` in `gui/main_window.py`).
- **Where Save As starts:** the home folder under the template's file
  name, so the user's copy keeps the template's recognisable name until
  they change it.

## Mean elements at the critical inclination (2026-10-27)

The user: "Continue as per your recommendations" (the audit's critical
findings first). It changes what the tool computes, near the critical
inclination only; the overhaul's "UI only" rule covered the overhaul,
which has ended.

- **Basilisk's map, evaluated at the band's edge:** within 1 deg of
  63.435 or 116.565 deg, `clMeanOscMap` is called at the nearer edge and
  the inclination difference carried across (`engine/mean_elements.py`),
  both ways (osculating to mean for the lifetime's start, mean to
  osculating for its density ring) and for the mean-element series of a
  run. Outside the band it is Basilisk's map, bit for bit, so nothing
  else changes.
- **Not an orbit-averaged map everywhere:** averaging the J2 motion over
  an orbit has no singular terms and is the test's reference, but it
  would change every lifetime slightly and cost a propagation per state;
  the edge evaluation agrees with it within 0.4 km of perigee (600 km
  orbit) and 0.7 km (Molniya) across the band.
- **1 deg:** at the edges (62.4 and 64.4 deg) the plain map is within
  about 1 km of the average for a Molniya orbit (0.5 km at 62 deg, 1.1 km
  at 63.9 deg); nearer the critical value it grows (17 km at 63.4 deg).
  Narrower bands were not tried.

## The propellant budget's rocket equation (2026-10-27)

The user: "Continue as per your recommendations", after the audit of
2026-10-27 recommended fixing its critical findings first. This is the
first change since the UI overhaul (1.3.0) to what the tool computes; the
overhaul's "UI only" rule covered the overhaul, which has ended.

- **The mass before each burn:** the budget applied `m * (exp(dV / Ve) - 1)`
  with `m` the phase's starting mass. That form is the rocket equation
  only for the mass after the burn; from the mass before it the
  propellant is `m * (1 - exp(-dV / Ve))`. With the total propellant in
  the starting mass, the old form gave `P = (D + P)(e^x - 1)`, which has
  no solution from `e^x = 2`. The guideline's own text was not consulted
  (it is not in the repository); the physics decides, and the module
  docstring says what changed.
- **In order:** each contributor burns from the mass the ones before it
  left, so the total is the rocket equation for the whole mission
  whatever the order of the rows; a row with a given propellant (from a
  run, attitude control, ignitions) lowers the mass too.

## The first run's end without plotly's first-use cost (2026-10-26)

The user: "Continue" (the next item offered: the end of a run, K-23).

- **Plotly warmed in a worker:** plotly builds its figure classes, their
  validators and narwhals' plugins on first use; the first run's first
  plot paid 0.2-0.3 s for it on the GUI thread. When the start-up read has
  finished, `_FigureWarmUp` (beside `_SpaceWeatherWarmUp`, kept and
  stopped the same way) builds and serialises one small figure laid out
  as the Results page lays one out (`results_widget.warm_up_figures`):
  plain Python, nothing of Qt, its figure thrown away. A run that ends
  before the warm-up has (a few seconds after start-up) still pays for
  what is not loaded yet, as before.
- **Kept:** the pauses after the last step of a run's end (25-55 ms on
  `develop`, 25-38 ms here) are Qt's own event processing while the
  workers save the run, summarise it for Overview and explain it; no
  Python on the GUI thread stands out in them.

## Opening a template faster (2026-10-26)

The user: "Continue" (the next item offered: opening a template, K-23).

- **One check per scenario loaded:** `from_scenario` sets each field, and
  each set was an edit that validated the whole scenario; it now fills
  every field, then validates once (`ScenarioEditorWidget._loading`).
  The problems shown are those the last of the four checks gave.
- **The labels prepared at idle:** the titles for messages about a
  spacecraft are the same for every editor, so they are kept per process
  (`spacecraft_editor._label_titles`). When start-up has settled (the
  reference data read), the main window starts their form as its hidden
  child; it builds a section per event-loop turn, as a page's form does,
  and is read and deleted when complete. A title asked for first still
  finishes the form at once. Its longest turn is the Power section,
  about 0.1 s, once per process, while nothing else happens.
- **The last observed day kept on the data:** `real_data_path` looked
  through every day of each space-weather file for its last observed
  day on every edit-time check (10 ms); `CelestrakData.last_observed`
  finds it once. The engine's result is the same day; nothing computed
  changes.
- **No window size for an embedded Environment form:** like a page's
  spacecraft form, it takes the page's size, so the content is no longer
  measured for a window (8 ms per open).
- **Kept:** the Environment form is still rebuilt on each load (about
  30 ms, with 12 ms of it taking the old form out of the window); loading
  new values into the same form would need a second way to fill it,
  kept in step with the constructor.

## The messages' titles without a hidden form (2026-10-26)

The user: "yes, remove the hidden label form" (K-19).

- **Titles kept as text, the form deleted:** a message about a spacecraft
  whose page has no form was worded from a new spacecraft form built
  for that and kept hidden. `SpacecraftLabels` builds one at the first
  title asked for, reads the title of every code of the schema (197:
  the spacecraft's fields, its sections' fields, the orbit's), keeps
  them and deletes the form. The titles are the same (a test compares
  them with a form's for every code and for template 18's messages).
- **A code outside the schema** (a key of `fsw_params`, a list item's
  field) builds a form once for it; its title is kept too.
- **Most words need no form:** `field_title` answers "" at once for a
  word that names no spacecraft field; that part is now a function both
  use, as is `problem_text`, so the two cannot drift apart.
- **The ground station's label form stays:** it is small.

## The spacecraft page, a section at a time (2026-10-26)

The user: "yes, build the spacecraft page a section at a time" (K-23).

- **The code of each section moved unchanged** into its own method; the
  pages are made first, in their tab order. A script cut the constructor
  at its section headers, so no line inside a section was retyped.
- **Built in the order they always were:** a section's code may use the
  widgets of the sections before it (it ran after them before). So
  showing a later section builds every section before it too.
- **Orbit / mass at once, the rest one per event-loop turn:** the page
  is complete about a second after it is shown, so a run, an undo or a
  save never meets a half-built form in practice. When something does
  read a field of a section not built yet (`to_dataclass()`,
  `field_widget()`, a handler), `__getattr__` builds the rest first: no
  reader needs to know.
- **Not left unbuilt until visited:** `to_dataclass()` reads every
  section after every edit; keeping a section unbuilt would mean
  reading its fields from the config instead, field by field, where a
  field put in the wrong section would quietly lose an edit.
- **The orbit-only adjustments apply per section**, each group once,
  as its section is built; `finish_form` runs per section.
- **The dialog used on its own builds every section at once:** it sizes
  itself from all of them.
- **No gain for the theme switch:** every section is built a second
  later and Qt restyles them all (K-19 stays).

## The theme switch (2026-10-26)

The user: "yes, start on the theme switch" (K-19).

- **Set Fusion only while no sheet is set:** with a style sheet set,
  `app.style()` is Qt's style-sheet style and its `name()` is empty, so
  the check for Fusion failed on every switch and set it again, a full
  restyle before the sheet's. The sheet only ever goes on top of Fusion.
- **The sheet is still cleared before the new one:** measured again, a
  switch without clearing took 3.5-4.1 s, against about 0.5 s with it.
- **What is left is per widget, not per rule:** a one-rule sheet costs
  about 0.3 s of the 0.5 s; the full 195-rule sheet adds 0.1-0.15 s. Only
  97 of about 2,700 widgets are shown, but Qt restyles every one. Fewer
  hidden widgets (the spacecraft page built a section at a time) is the
  next step; trimming the sheet would gain little.

## After the overhaul (2026-10-25)

The user: "fix the engine messages and the shortcut conflict".

- **Engine messages name Settings > Reference data:** the M2a decision
  kept "Tools > Reference Data" in two engine messages because the engine
  did not change during the overhaul. The overhaul is done and the user
  asked for it: the support-data error and the Earth orientation warning
  now name where the dialog is. Text only; nothing the engine computes
  changes, and no output file carries either message.
- **Alt+Backspace is Clear Time Cursor's alone:** Qt's standard Undo keys
  include Alt+Backspace on Linux and Windows, and a key bound to two
  enabled actions fires neither ("Ambiguous shortcut overload"), so once
  there was anything to undo, Alt+Backspace did nothing. Undo keeps its
  other standard keys (`Ctrl+Z`); Clear Time Cursor keeps Alt+Backspace,
  the key the manual, tips and DESIGN document. A test now checks that no
  two commands share a key.

## M9 Final pass (2026-10-22)

Recorded after measuring, before the changes. `scripts/measure_ui_baseline.py`
was run on this machine for both the code the plan's baseline was taken on
(`66949b4`) and M8: the machine is slower than when the plan was written
(the same code now starts in 2.5-2.8 s, not 1.69-1.97 s), so M9 compares
the two on this machine, in the same session, as the plan's §3 asks ("re-
measured on the same kind of machine").

- **Before and after on one machine:** `docs/ui/perf_after.json` holds the
  M9 run and `docs/ui/perf_baseline_rerun.json` the baseline code's run
  of the same day; BEFORE_AFTER.md compares those two, and quotes the
  plan's original figures beside them.
- **The spacecraft forms:** M8 made the first visit to a spacecraft page
  and the editor dialog slower than before the overhaul (671 against 541
  ms; 554 against 415 ms). Each tab page was built, then moved into its
  scroll area, then into the tabs, and the embedded dialog turned into a
  widget last: each move restyles the whole tree under the app's style
  sheet. Pages are now placed before they are filled, and an embedded
  form is a widget from its first line; an embedded form skips measuring
  its tabs for a window size it never takes.
- **Start-up:** the reference data inventory (1.5 s of the window's
  constructor: importing Basilisk, parsing the space-weather file, hashing
  files) was computed twice on the GUI thread, for the Reference data
  dialog and the status bar. It is now read once, after the window is up,
  in a spawned child process (`gui/reference_data_process.py`, as the
  Monte Carlo batch runs): on a worker thread it still held the
  interpreter for most of that time, stalling the new window for up to
  0.7 s. The child returns the Basilisk version with the files, so the
  status bar does not import Basilisk on the GUI thread either. The status
  bar and the dialog fill in when it is done (about 1.5 s later); the
  dialog's Refresh and the refresh after a download stay synchronous, as
  before. Closing the window ends the child (it only reads). Checking a
  scenario's dates needs the space-weather file parsed in the window's
  own process, which the old start-up did as a side effect: without it
  the first scenario opened took 0.5 s longer. A worker thread parses it
  once the child has answered; part of that parse holds the interpreter,
  so it costs one stall of about 0.2 s, about 1.3 s after the window
  appears, where it cost 0.5 s on the first open.
- **The 50 ms first visit** is not reachable for the spacecraft page
  without building its tabs lazily, a rewrite of a 2,000-line editor whose
  tabs read each other's fields: not done; the measured value is recorded.
- **Keyboard-only walk** (`tests/gui/test_keyboard_walk.py`, new): each
  area by its shortcut, then Tab must reach every control in it that takes
  the keyboard, and never land on a hidden widget. An exclusive group of
  buttons (radio buttons, a segmented control) is one stop, chosen with the
  arrows, as in Qt. It found a keyboard trap: Tab in the scenario's
  description typed a tab instead of leaving it, so nothing after it (the
  Form · JSON toggle, the area's commands, the rest of the page) could be
  reached by Tab. Plain-text boxes now pass Tab on (as the JSON view and
  the script and parameter boxes already did), and read-only tables do
  too (the arrows move in them); tables that are edited (facets, data
  handling) keep Tab from cell to cell, which leaves the table after the
  last cell.
- **The garbage collector after a run** (70-83 ms full collections, held
  from M6b): not changed. Tuning the collector's thresholds would move the
  pauses, not remove them, and freezing the run's objects would keep them
  alive for the session; recorded with the end of a run's measurement.
- **Version:** the plan says 1.2.0, written before 1.1.1 and 1.2.0 were
  released (2026-10-21). The UI overhaul's release is **1.3.0** in every
  version file. Tagging and releasing stay the user's.

## M8 Reports, exports and Settings (2026-10-22)

Recorded before coding, after reading the exports of §5.3, the Reports
area (Flight Software only) and the Settings page (appearance, reference
data, layout, keyboard and About as commands).

- **Reports › Exports**, the area's first page: every export of §5.3 in a
  `DataTable`: what it writes, its format, where it is made (the view and
  its button), the default destination, the provenance written beside
  it, and when this machine last wrote one (UTC). Enter or a double-click
  opens the view that makes it. The time is kept by a small export log
  (`gui/export_log.py`, the app's settings, not any file it writes),
  which each export records after it succeeds.
- **The per-view Export buttons stay as they are.** The plan's "one
  Export button per view opening the same export sheet" would move every
  view's buttons for no new export; Reports › Exports is the one place
  that lists them all. Recorded here as not done.
- **Export files byte-identical to 1.1.0, tested:** a script
  (`scripts/make_export_references.py`) writes each export the GUI makes
  from fixed inputs, through the same engine and widget functions; run on
  1.1.0's code (commit `1c7d76f`, the 1.1.0 release) it wrote the
  references, kept in `tests/data/exports_1_1_0.zip` (a zip: the
  repository's line-ending and end-of-file rules would change a CSV's
  CRLF or a file that ends without a newline), and a test runs it on this
  code and compares every byte. The `.obj` comes from a model of simple
  shapes made in the script (no template has a model). Run on 1.2.0's code
  (commit `c92f900`, the latest release) the script writes the same
  bytes. Covered: the results CSVs (with their
  provenance), the events CSV, the Mission Output CSV, the Monte Carlo
  table, the budget CSV, the `.obj` model and the SIL report. Not
  covered, with the reason: the PNG and SVG plots (drawn by the web
  engine, not by this code), the flight-software project (already
  checked byte for byte against Basilisk's files by `test_fsw_export.py`)
  and the Vizard file (written by Basilisk during a run).
- **Settings › Appearance** adds:
  - **UI scale** 90, 100, 110 or 125 %, applied at the next start
    (`QT_SCALE_FACTOR` is read once, before the window exists; a live
    change would need every size in the theme recomputed and every page
    laid out again). The page says so.
  - **Reduce motion:** toasts fade in and out over 150 ms (the design's
    120-180 ms); with reduce motion on they appear and go at once. It is
    the only motion the app has.
- **Settings › Vizard:** the Vizard program's location, with Browse and
  Clear (the one `vizard_launcher` remembers).

## M7 Timeline and plots (2026-10-22)

Recorded before coding, after reading the Timeline and timing it with
10,000 events (`scripts/measure_timeline.py`, new; synthetic passes and
eclipses over a year, given to the Timeline's own entry point): showing
them held the window about 730 ms, a search keystroke 2.3-2.6 s, clearing
it about 1.5 s, a zoom 1.6-1.7 s. The table builds a `QTableWidgetItem`
per cell and sorts them in Python; the timeline draws every event on
every paint and looks for the one under the pointer among all of them.

- **The table is a `DataTable` whose rows are made when shown:** the
  events in a sequence that formats a row when the view asks for it, and
  sorts itself by each column's values with NumPy (a header click), so
  neither filling nor sorting walks every cell. Its text, columns and
  export stay as they are.
- **The search** matches against each event's text made once per run, not
  on every keystroke.
- **The timeline draws what it can show:** per lane, the events in view
  (found by bisection), merged where they fall on the same pixels; the
  event under the pointer is found by bisection too.
- **A UTC axis with `Z`** when the run has an epoch (ticks at round UTC
  times: "08:00Z", the date at midnight), elapsed time without one.
- **Zoom and pan:** the wheel zooms around the pointer (as now);
  Shift+wheel, a horizontal wheel and a right- or middle-button drag pan;
  `+`/`-` zoom, the arrow keys pan, `0` or Home fits. A left click or drag
  still sets the time cursor, which the plots share (as now).
- **Lanes** stay one per spacecraft and kind, a pass's per station and
  spacecraft (as now).
- **Plots:** the display decimation (`_MAX_PLOT_POINTS_PER_LINE`) and the
  time cursor linked across the grid are already there and tested; M7
  adds a test that an export writes every sample.
- **Measured after** (`scripts/measure_timeline.py`, three runs): showing
  10,000 events held the window 35-38 ms, a search keystroke 37-39 ms,
  clearing it about 10 ms, a zoom 5-8 ms, a paint 7-13 ms; at most
  39.4 ms. Met ("without a stall over 50 ms"). Besides the lazy rows and
  the lanes, it took: column widths from font metrics over the first
  rows (Qt's own sizing asked for every role of every sampled cell), no
  filter proxy for a table its owner filters (the proxy called Python
  once a row), one UTC conversion per 128 rows shown (each call costs
  about 4 ms whatever its length), and the axis's UTC span converted once
  a run, interpolated between its ends (TDB - UTC drifts milliseconds
  over a run; the labels are to the minute).
- **The 3D model view** is already created only in the 3D model editor,
  opened on request: lazy and opt-in as asked. Every measurement in this
  overhaul runs with software rendering (offscreen, no GPU), the case
  `--disable-gpu` forces.

## M6b The tables and analysis views (2026-10-22)

Recorded before coding, after reading Output, Monte Carlo, Compare, End
of Life, Budget and the Dashboard, and timing the end of a run (template
23, the second and third runs of a session: 81-132 ms in one slot, of
which showing the Output page 32-54 ms, the results view 20-33 ms and
filling Output's table 12-22 ms).

- **One `DataTable` component** (`gui/data_table.py`): a `QTableView`
  over a `QAbstractTableModel` with the table rules (CLAUDE.md, Tables):
  a sticky header, numeric columns right-aligned in the numeric font with
  their unit in the header, Ctrl+C and Copy as TSV, a column-visibility
  menu on the header, row hover, no zebra, and an empty state with its
  primary action. Filtering is a predicate the view gives it (Output's
  filter shows report columns or rows); sorting is on where rows have no
  order of their own. Group rows span the table.
- **Output and Monte Carlo move onto it.** Each keeps its text, its
  filter and its export as they are; a test that read a `QTableWidget`
  item reads the table's cell or header instead (TEST_CHANGES).
- **Compare, End of Life, Budget and the Dashboard (Telemetry)**, as
  built: Budget's three tables and Compare's three are a `DataTable`
  (Budget's worst case a bold row, a row picked with `row_chosen`;
  Compare's "(same)" cells muted). Compare's run switcher is its list of
  runs to tick, as before. End of Life already shows its results as
  tiles, and the Dashboard's group boxes are headings, not frames, since
  M4a's style sheet: both are kept as they are.
- **The end of a run, as built:** shown in steps, one an event-loop turn
  4 ms apart (the results view; the dashboard, timeline, run record and
  analyses; Output; the view shown), each 17-31 ms after the first run of
  a session. The run's save starts 1 s later (its zip writing shares the
  interpreter with the GUI thread and doubled the steps' time beside
  them). A new run, clearing the views or closing takes the steps left.
  Tables size their columns once when filled (ResizeToContents measured
  every cell at every layout).
- **Measured after** (`scripts/measure_run_end.py`, template 23, two
  sessions of three runs): the run's own slot 21-36 ms after the first run
  (was 102-110 ms); the longest stall in the 3 s after it 47-57 ms in most
  runs, up to 151 ms when a full garbage collection (71-83 ms) fell in it.
  **Not met** ("no stall over 50 ms"): the remainder is the collector and
  the Overview's worker sharing the interpreter; M9's performance pass
  holds it. The first run of a session: 197-268 ms (the first results
  view and figure).

## M6 Results overview and analysis views (2026-10-22)

Recorded before coding, after reading the Results views and timing a plot
switch (`scripts/measure_plot_switch.py`, new; template 23, twelve plots
shown one after the other in the selected cell, two runs on M5b's code):
each switch held the window 59-97 ms (median 72-76 ms), the first one, a
three-line plot, 275-304 ms; the plot was drawn about 400 ms after the
click (354-692 ms). Nearly all of it is building the Plotly figure in
Python (its two `update_layout` calls validate every property), then
writing the page and reloading it with plotly.js.

- **Split before starting, as M4 and M5 were (§8, "Scope"):**
  - **M6a, the Overview and the plot view:** Results › Overview with the
    run's metric cards and its provenance in a popover; the plot page
    persistent, plotly.js loaded once; switching plots under 50 ms, which
    is also what is left of the end of a run's stall (M5a).
  - **M6b, the tables and analysis views:** Output and Monte Carlo as a
    `DataTable` (a `QTableView` with the table rules), Compare's run
    switcher, End of Life, Budget and Telemetry from the components.
- **Overview cards come from `engine.run_summary.summarize`,** as
  Compare's summary does: one card per figure, its label, value and unit
  (in the header of no table: on the card). A card is coloured only where
  the scenario sets the threshold: the lowest link margin below 0 dB (the
  margin already includes the required Eb/N0) and the battery's lowest
  charge at 0 are critical, with an icon and a word; every other card is
  neutral. The figures are computed off the GUI thread.
- **One persistent plot page:** loaded once with plotly.js; a change of
  plots, layout or theme sends the figures' JSON to it (`Plotly.react`),
  with no reload. The page tells the view when a plot is drawn (and
  whether Plotly drew it without an error). A theme switch loads the page
  again (its fonts and surface).
- **Figures are built once and kept** per plot until the result, the
  theme, the x axis, the comparison or the event bands change; showing
  another plot builds only that one. A figure is built in one validated
  construction (its traces and layout together), with the same JSON as
  before (checked on every plot of a template 23 run, three x axes, both
  themes: the same objects; only the order of keys in the text differs,
  and no file holds that text), so exports and every saved image are
  unchanged.
- **The layout is saved after the click,** not in it (a timer; the
  QSettings write took about 15 ms). Reading a saved layout, hiding the
  view and quitting write what is pending first.
- **Start-up's objects leave the garbage collector's full collections**
  (`gc.freeze()` once the window is up, after a collection). A full
  collection walked them all: 190-234 ms on the GUI thread wherever it
  fell, a plot switch or a keystroke. Freezing again after each run would
  keep a whole simulation's cyclic garbage for good, so it is done once.
- **Measured after** (`scripts/measure_plot_switch.py`, which freezes as
  the app does; four runs, 48 switches): a switch holds the window at
  most 34.4 ms (median 19-22 ms), and the plot is drawn after about
  110 ms (median 106-126 ms; was about 415 ms). Met.
- **The end of a run stays held, now for M6b** (`scripts/measure_run_end.py`):
  102-110 ms after the first run of a session (M5a: 152-163 ms; the first
  311 ms, was 519 ms). Of what is left, the Output page (filling its
  command table and showing it) is about half; M6b rebuilds it as a
  `DataTable`.

## M5b The Run area's controls (2026-10-22)

Recorded before coding, after reading the run mode menu, the Vizard
dialog, the SIL prompts and the Monte Carlo folder picker.

- **A Run page, first in the Run area,** holds what the next run uses,
  for the mode chosen: the options that were menu entries and dialogs.
  End of Life, Budget, History and the Log stay beside it.
- **The mode is a segmented control, Single · Monte Carlo · SIL,** in the
  Run area's header, replacing its "Single run ▾" menu button. The top
  bar keeps its compact mode menu: it is on every area, where three
  segments would take the room of the title.
- **Single:** Live plot as a check box (the same command as before, with
  its palette entry), and the Vizard options as a form on the page,
  applied as they are edited (the dialog's form, embedded). Vizard
  Configuration opens the page there; Launch Vizard stays a command.
- **Monte Carlo:** the archive folder as a field with Browse...,
  remembered per scenario (by its file, or its name when unsaved); Run
  uses it without asking. An empty field still asks with the folder
  picker (a chooser, not a question). Overwriting a folder that holds a
  batch stays a confirmation, the one destructive question (§5).
- **SIL:** the spacecraft whose flight software runs (those that can be
  exported) and the run's options (the SIL dialog's form, embedded), on
  the page; Run starts it without a prompt. With none that can be
  exported, the page says why and where to fix it.
- **The header's Live plot and Vizard Configuration buttons go:** they
  are on the page. Their commands stay in the palette.

## M5 Run and logs (2026-10-22)

Recorded before coding, after reading the run, the run store and the
Log, and timing the end of a run (template 23, a second run in the same
window: 286 ms in one slot, of which the results view 75 ms, the run
list 75 ms, Compare 58 ms, saving and pruning 22 ms; the first run of a
session 978 ms).

- **Split before starting, as M4 was (§8, "Scope"):**
  - **M5a, the end of a run and its record:** saving and pruning in a
    worker; the rest of the end of a run broken into steps, none of which
    holds the window long; History (the runs, loaded in a worker); the
    Log's records of each run, in JetBrains Mono, with its filter, search
    and copy.
  - **M5b, the Run area's controls:** the mode as a segmented control,
    and the options inline (Live plot, Vizard, the Monte Carlo archive
    folder, SIL) instead of menus and dialogs.

  Each is one pull request a reviewer can follow; M5a carries M5's
  performance criterion.
- **History needs no new file field.** A saved run already has when it
  started (its provenance's `run_started_utc`) and finished, whether it
  was cancelled, and its provenance: the duration and the status come
  from them. File formats stay as they are (the overhaul's rule). Runs
  that failed, and Monte Carlo batches, are not in the run store; History
  lists them for the session they ran in, from memory.
- **The results view stays as it is in M5:** it rebuilds its plots when a
  run ends, and M6 rebuilds that view. M5 moves it to its own step after
  the others, so it is the only one that can hold the window; what it
  costs is measured and written down.
- **Measured after:** the end of a run holds the window 152-163 ms (was
  301-323 ms; the first run of a session 519 ms, was 788 ms), nearly all
  of it the results view's figure. Not met; M6 holds it.
- **Compare is refreshed when it is shown,** not at the end of every run
  (its plot cost 58-113 ms there); the results view redraws in
  `set_runs` only when the run compared changes.
- **History's double-click compares** the run with the one shown in
  Results: Results shows one run at a time, and drawing another dashed
  beside it is what it already does.
- **The Log's run records come from the GUI** (`spacemissionstudio.run`):
  the engine logs nothing at INFO during a normal run, and it is not
  touched.

## M4b Editing flow (2026-10-22)

Recorded before coding, after reading every editor and measuring the
refresh an edit triggers (`scripts/measure_ui_baseline.py`; a profile
of each part on all 31 templates).

- **Inline, not the inspector, for devices and dispersions.** The
  criterion allows either. The inspector already has one job (the
  focused field: label, value, range; M2), and a form there would give it
  two. The device and dispersion lists get their form under the list on
  the same page, as the mission sequence's step form already is: select
  a row and its form shows; an edit applies once it validates, after the
  same 300 ms settle as a spacecraft's page; a value that does not
  validate is marked at its field and not applied.
- **Add creates the item and opens it:** a spacecraft (from its
  template), a ground station, a device or a dispersion is added with
  its defaults and a name not yet taken, and its page or form opens.
  Nothing modal comes first; Remove and Undo take an unwanted one back.
- **Mission steps need no change:** their form has been inline since
  U-01. The plan's §5 table also suggests the inspector for them; the
  inspector point above applies.
- **Dialogs that make things stay dialogs:** the template picker, the
  Walker, phasing and ROE generators and the 3D model editor create or
  replace several values at once, from inputs that are not the
  scenario's. The brief keeps modal dialogs for multi-step work. The 3D
  model page is §5's, not M4's.
- **The list widgets keep their dialog for a list used on its own:** the
  app has no such use (each list lives in the Scenario editor, which
  edits inline), but their tests build them alone. Removing the path
  would remove those tests.
- **Undo stays `ScenarioHistory`.** Every way of editing (a form, a list,
  the JSON, a generator, Undo itself) ends in one scenario snapshot after
  the edit settles. `QUndoStack` wants a command per kind of edit with
  its own undo, which would re-implement what restoring a snapshot does
  for each of them; wrapping snapshots in commands would add only a
  `QUndoView`, which nothing shows. The criterion keeps
  `ScenarioHistory` when `QUndoStack` does not fit.
- **Form · JSON is a toggle in the Scenario area's header,** replacing
  the JSON node of the tree (§5 table). JSON mode shows the text in
  place of the tree and its page. Back to Form applies the text first,
  through the same parsing as opening a file. Text that does not parse
  or validate keeps JSON mode, with the problem in its banner and a
  Discard button that restores the scenario's text.
- **Explain is the tree's first node, "Overview",** and the Explain dock
  goes. View › Explain opens it. Its title counts what to check, as the
  dock's did. The plan's §5 also has the inspector show the summary when
  nothing is selected; that is not part of M4's criterion and is left
  out.
- **Only the explanation moves off the GUI thread,** because it is the
  cost: `engine.scenario_explainer.explain` takes up to 49 ms per edit
  (26_earth_observation_data_downlink), and rendering it 4–10 ms. Building
  the scenario, the stale-results check, the top bar and the analyses'
  inputs take under 1 ms together and stay immediate, so nothing else
  lags an edit. The explanation is asked for 250 ms after the last edit,
  computed in a `QThread` from the scenario built at that moment, and
  shown only if no later edit is waiting (an older answer is dropped).
- **Not met, recorded:** the keystroke itself is at most 47.2 ms (M4a:
  86.4 ms), but a stall over 50 ms still follows a keystroke on about
  one template pass in 40, at up to 77.3 ms, not on the same template
  twice across sweeps (M4a's code: up to 140.5 ms). The garbage
  collector, the autosave and the rendering are ruled out; the cause is
  not found. M9's performance pass holds it (the plan's §7 status has
  the numbers).
- **A closed window stops its autosave and its explanation:** a window
  closed but not yet deleted autosaved its discarded scenario into
  whatever home the next test had (a test failed on it), and a waiting
  explanation could start a thread for a window going away.
- **Inline forms follow fields added later:** a device's Kind rebuilds
  its fields, which `watch_edits` had not connected; it now marks the
  fields it follows and connects new ones after each edit.

## M4a Forms (2026-10-22)

The user (2026-10-22): "once CI is green continue as per your
recommendations". M4 is split into M4a and M4b, recorded in the plan
before starting (§7 status; §8 allows a split).

- **M4a first: the forms; then M4b, the editing flow.** M4 is one of the
  two heaviest milestones (§7): every field of the editor changes how it
  shows its unit, and four dialogs become inline editors. Two pull
  requests keep each reviewable, as M2's did.
- **One walker, not 147 edited rows:** `finish_form(root)` runs at the
  end of each editor's constructor. For every form row labelled "Name
  [unit]" whose field holds numbers, it moves the unit into those fields'
  suffix and leaves "Name" as the label. Adding a row needs nothing more,
  and the rule cannot drift between forms. Only units listed in
  `gui/units.py` move; a bracket holding something else stays in its
  label (a JSON key, "lo, hi").
- **Units typeset in the field, ASCII elsewhere:** the field shows "m²",
  "kg·m²", "°", "Wh"; file names, field names, messages and exports keep
  the code's spelling. "days" stays a word rather than "d".
- **Messages keep "Name [unit]":** they name a field through its form
  label (`feedback.row_label`, `gui.field_text`). The walker keeps the
  label's full text on it (`sms_full_label`), so "Dry mass [kg] must be in
  (0, 1e6]" reads as before. The inspector names the field the same way.
- **`NumberField` is the existing full-precision spin box** with the number
  look: `PreciseDoubleSpinBox` already keeps every value exactly (a plain
  `QDoubleSpinBox` once rounded template values). The look is right
  alignment, tabular figures and a width cap of 224 px, so a number sits
  beside its label rather than across a 600 px field.
- **A row too wide for its form wraps its field under its label**
  (`QFormLayout.WrapLongRows`), and rows of buttons or boxes wrap
  (`flow_row`). Without this the Power page, the Spacecraft page (the
  three generator buttons) and template 29's ROE helper row scrolled
  sideways at 1280 px.
- **Boxes in a row of several are 128 px and may shrink to 72 px;** their
  size hint follows the widest value the range allows (a million metres),
  which made a row of four 530 px.
- **Optional groups collapse:** every checkable group shows only its title
  while off, and ticked again shows what it showed (rows another control
  hid stay hidden). Monte Carlo's switch is a check box, not a group; its
  page does the same, with one line on what turning it on does.
- **"No boxes in boxes" needed no change:** M1 made group boxes headings.
  An audit of every page of every template finds no framed panel and no
  scroll area inside a page; the test keeps it so.
- **The Customize wizard follows the same units:** its curated key
  settings' suffixes are typeset. A setting it labels from its field
  name has the unit token split off ("record_interval_s" was "Record
  interval s", now "Record interval" with "s").
- **Forms are walked through their widgets and layouts, never their
  `QLayoutItem`s:** Qt deletes a layout item without telling PySide6, and
  the item's Python wrapper can then be handed out for a new object at
  that address. On CI's Windows job a `QMenu`'s new `QAction` came back
  as a `QWidgetItem` after the walker had visited every row of every
  form. `widgets.form_rows` and `layout_widgets` use
  `getWidgetPosition`, `getLayoutPosition` and `indexOf` instead;
  `feedback.row_label` uses `labelForField`.
- **The third-body perturbers stay in lower case:** the list's text is
  the body's code, which tests read. Showing "Mercury" means a data role
  and ported tests, which is outside M4a's criteria.

## M3 Home and templates (2026-10-22)

The user: "start M3 here". Home is rebuilt: template cards, recent
scenarios, New blank scenario, Customize, and a card instead of the
start-up dialog.

- **Three columns, with the reference-data card across the top while it
  asks:**
  - **Start:** New blank scenario, the recent scenarios and Open;
  - **Templates:** the cards, in as many columns as the width holds;
  - **Details:** the selected template's whole description, with Open
    template and Customize....

  The details keep what the old page showed below its list (the
  description with "What to look at" and "Try changing"). A card has
  room for one sentence only.
- **A card's three lines, all read from the template file** (no metadata
  added, plan §7):
  - **mission type:** the attitude mode (`simulation_mode`: Orbit only or
    Full attitude) with the first spacecraft's pointing mode (its
    `fsw_mode`, named as Explain names it), and the number of
    spacecraft;
  - **orbit:** the central body, then the first spacecraft's orbit;
  - **one line:** the description's first sentence.
- **The orbit line, in detail:**
  - a circular orbit (e < 0.01) shows its altitude ("550 km circular");
  - another shows its periapsis and apoapsis altitudes ("941 × 35095
    km");
  - a small body shows the distance from its centre, as Explain does,
    since it has no single radius;
  - then the inclination to 0.1 deg, and "Sun-synchronous" where Explain
    calls the orbit so.

  The body radii and the Sun-synchronous test are Explain's own
  (`engine.scenario_explainer`), imported, not copied. Explain's own
  orbit line ("SSO 97.59 deg, 550 km alt") gives the altitude from the
  semi-major axis even for template 02 (e = 0.7). The card is new text,
  so it gives the periapsis and apoapsis instead. The engine is
  unchanged.
- **Template 19 names no pointing mode:** it points by its comms link
  (`comms_pointing`), not by an `fsw_mode`, and the card says only what
  the file says.
- **The first sentence ends at ".", "!" or "?" before a space,** not after
  "e.g.", "i.e." or "vs.". Template 29's "Sun-synchronous. follower-1"
  ends a sentence even though a lower-case name follows. The sentence
  wraps to at most four lines on the card and then elides; the whole
  sentence is the tooltip.
- **No thumbnails** (Q4).
- **A filter over the cards:** with 31 cards, typing ("monte carlo") is
  quicker than scrolling. Every word must match the title, the two
  summary lines or the description.
- **The cards are one Tab stop:**
  - the arrow keys, Home and End move between them, and Enter opens one;
  - a card's own Open and Customize... are mouse targets;
  - the details' Open template and Customize... are the next Tab stops.

  31 cards with two buttons each would have been 93 Tab stops.
- **Each card keeps its own Customize...:** users had missed one shared
  button that needed a selection first (the old page's history). The
  details have Customize... for the selected card too.
- **One accent button on the page:** Open template, in the details. New
  blank scenario, Open a scenario file... and the cards' buttons are not
  accented (design rule 1).
- **A selected card** is `bg.selected` with an accent edge; a focused card
  has the 2 px ring. On a selected card its buttons use `text.primary`:
  the link colour on `bg.selected` is under 4.5:1 in the light theme. No
  contrast pair is added.
- **Recent scenarios:**
  - the last 10, newest first;
  - kept with `QSettings` in the app's own `settings.ini`, where the
    theme is kept: one settings file, already isolated per test by
    `tests/conftest.py`. No scenario or project file changes;
  - a file is recorded when it is opened (`open_path`) or saved;
  - the built-in templates are not recorded: they have their cards;
  - a file that is gone is marked "(missing)" with a caution icon (text
    and icon, never colour alone), and opening it says so instead of
    failing;
  - `Delete` takes an entry off the list and **Clear** empties it; the
    files stay where they are.
- **The files are checked when Home is shown,** on the GUI thread: at most
  10 `is_file` calls on local paths. A path on an unreachable network
  share could stall it. A worker for 10 calls is more machinery than
  that risk is worth, so it is not used.
- **The empty state's action is Open a scenario file...**, directly under
  it. There is one Open button on the page, not one in the empty state
  and another above it.
- **The reference-data card replaces the start-up dialog** (§5.2):
  - it asks at every start: the user's standing decision says "the user
    always should be asked", and the plan's "first-run card" names where
    the question is asked, not how often;
  - it offers the same three items with the same defaults, built by one
    function (`choice_boxes`) for the card and the dialog;
  - **Fetch now** runs the same worker in the background, with the
    card's controls disabled and an indeterminate bar (each item reports
    only when it is done), and its summary is a toast;
  - **Not now** hides it and fetches nothing, as Skip did.

  The dialog and `maybe_run_startup_fetch` stay, with their tests. The
  window no longer shows them.
- **A window opened on a file** (the command line, or a recovered
  autosave) shows the Scenario area first. The card waits on Home, so the
  question is still asked but is not in view until Home is opened.
- **Closing the window during a fetch waits for it,** as it waits for the
  End of Life and Budget workers, so a file is not cut off mid-download.
- **Start from scratch stacks its button under its text:** the Start
  column is 220–280 px wide, too narrow for the text and the button side
  by side.
- **A card paints its title and two summary lines itself** (`_CardText`:
  the font, a colour token read at each paint, a height from the font
  metrics), instead of using word-wrapped `QLabel`s:
  - with the labels, Home's first show took 108–193 ms, measured offscreen
    on this machine (`develop`'s list: 19–29 ms), mostly the labels'
    height-for-width in the first layout;
  - with `_CardText` it takes 64–135 ms over four sets of runs. The
    cards' 62 buttons are a good part of the rest: 64–68 ms without them
    in a trial.
  - It is still over the 50 ms of design rule 6. Home is the page the
    window opens on, so this time is part of start-up: the window's first
    show took 184–246 ms against 98–121 ms on `develop`, with the
    labels. It is not a stall after start-up: Home stays built, and
    showing it again lays nothing out anew.
  - M9's criterion (the first visit to any page under 50 ms, start-up
    faster than the baseline) holds this value. Building the cards when
    first scrolled into view, or painting them in one view with a
    delegate, are the options there.
- **The names stay:** `LoadScenarioWidget` (also `HomePage`) and
  `MainWindow.load_scenario_widget`. Tests and scripts reach Home through
  them, and a rename would hide the real changes in noise.
- **Template descriptions** (left over from M2a): "the Events tab" is
  "the Timeline" in templates 22 and 26, "Events:" is "Timeline:" in 29,
  and "Explain, in the side panel" is "in the panel on the right" in 22.
  The template files changed only in those words; they are regenerated
  from `scripts/_template_descriptions.py`.
- **`compare_tab.png` and `monte_carlo_tab.png`** (left over from M2a)
  are now captured by `scripts/capture_screenshots.py`. It runs template
  22 a second time, two days long, as the manual's caption says, and
  template 25's batch into a temporary folder.

## M2a Shell (2026-10-21)

The user: "start M2 here". M2 is split into M2a and M2b, recorded in the
plan before starting (§7 status; §8 allows a split).

- **M2a first: the shell, then M2b the panels.** The shell changes every
  path to every screen; the panels each change one widget. Two pull
  requests keep each one reviewable.
- **Areas host the existing screens unchanged:**
  - Home: the Templates page.
  - Scenario: the scenario editor, without Templates and Analyses in its
    tree.
  - Run: the run options, End of Life, Budget and the Log.
  - Results: Plots, Dashboard, Output, Monte Carlo and Compare.
  - Timeline: the Events view.
  - Reports: Flight Software.
  - Settings: appearance, reference data, layout, keyboard and about.
  - Help: the manual.

  Rebuilding the screens is M3 to M8.
- **End of Life and Budget keep their inputs and results on one page, in
  Run:** Q3 puts the inputs in Run › Analyses and the results in Results.
  Splitting a page means rebuilding it (M6), so M2a moves each page whole
  to the area that holds its inputs.
- **Ctrl+1 to Ctrl+6 open the six areas:** the order of the rail, one key
  each, shown in the rail's tooltips. Settings and Help have the palette
  and F1.
- **The 10 icons added for the rail and top bar come from the same
  `lucide-static` 1.52.0 archive as the 35 bundled in M1,** checked
  against the archive's recorded SHA-256 and npm integrity:
  - chart-gantt, chart-line, circle-help, file-output, house;
  - panel-left-close, panel-left-open, redo-2, settings, undo-2.

- **The window opens on Home:** picking a template or a file is a new
  user's first move, as when the window opened on the Templates node.
- **Home's header has no buttons:** its page already has New blank
  scenario and Browse for a file...; New and Open are also `Ctrl+N`,
  `Ctrl+O` and palette commands.
- **The top bar's search is a button that opens the palette,** not a
  text field of its own: one palette, the one the shortcut opens.
- **The shortcut list shows a command's first key:** a standard key binds
  several on some platforms (Redo: Ctrl+Y, Ctrl+Shift+Z, ...); the first
  is the one to learn, as the old shortcuts dialog showed.
- **Settings > Keyboard is a `QTableWidget`,** as the dialog was; the
  `DataTable` component comes with the tables' rebuild (M6).
- **The saved layout's version is 2:** the toolbars are gone, so a layout
  saved by an earlier version is ignored once; the side panel starts
  where a new window has it.
- **Engine messages keep "Tools > Reference Data":** the engine does not
  change during the overhaul (`CLAUDE.md`). The palette lists that
  command under that name, so the message still leads to it; the
  troubleshooting page says where it now is.

## M2b Panels (2026-10-21)

The user: "start M2b here". M2b is the second half of M2 (above).

- **Problems is a bottom dock with a table:** a `QTableView` over
  `ProblemsModel`, as `CLAUDE.md` sets for tables. Its columns:
  - **Severity**: the word and an icon, colour never alone;
  - **ID**: the field path the message is about (`epoch_utc`,
    `dry_mass_kg`), "-" when it names none;
  - **Object**: Scenario, Propagation setup, the spacecraft's or ground
    station's name, Mission sequence or JSON;
  - **Message**: the text the Problems list showed before.

  The ID and the object come from `problem_location.locate`, which the
  jump to the field already used: nothing new is parsed. Errors come first,
  then the scenario's order; a heading sorts by its column.
- **No filter field or column menu on the Problems table yet:** it has
  four columns and a few rows. The `DataTable` component (M6) brings both
  to every table.
- **The counts:** on the panel's title ("Problems (2)"), always in the
  status bar ("1 error · 1 warning", "No problems") and in the top bar
  only while there are any; both buttons open the panel. Qt names a
  dock's toggle after its title, so the command is named "Problems" again
  after each count.
- **The run job and the chip are in the status bar,** before its other
  items, where §5.1 puts the jobs. The chip is hidden while the job is
  shown, because both said "Running 80 %"; afterwards it says how the run
  ended. One job at a time: Run is disabled while a run or a Monte Carlo
  batch goes, so the "job list" has one entry.
- **The status bar fits 1280 px during a run:**
  - the job's phase elides (80 to 320 px) and its bar is 72 px wide;
  - its button says **Cancel**, its key (Esc) in the tooltip, as
    `CLAUDE.md` puts shortcuts;
  - the Earth orientation and frames entries elide down to 48 px, their
    tooltips holding the whole text;
  - the job asks the status bar to lay it out again when its text grows
    (a `QStatusBar` does not notice on its own: the time was cut to
    "0:02 elap" in the harness's run-in-progress screen).

  Measured at 1280 px with the longest data text ("12 of 14 need
  attention") and "80 % · 0:40 elapsed · about 0:09 left", with the theme
  applied: the status bar's minimum is 1207 px. With the theme applied it
  was 1266 px before Cancel and the bar shrank, which left 14 px.
  The test measures with the theme applied: Qt's default point-size font
  measured twice as wide on the Windows runner (192 dpi, an 800 px screen),
  which says nothing about the app's own fonts.
- **The inspector is two docks, Inspector over Explain,** not one dock
  with tabs. Each one is shown, hidden and sized on its own. Explain leaves
  for Scenario › Overview in M4.
- **`Ctrl+I` and `Ctrl+J` toggle the Inspector and Problems panels,** as
  §5.2 sets; "Side Panel" is gone, its keyword finds the Inspector. A
  panel shown from the keyboard takes the focus, so its table is usable at
  once. Explain has its command and its palette entry, with no shortcut.
- **The validation strip under the editor stays until M4.** §5.2 removes
  it once Problems holds what it says. It is part of the scenario
  editor, which M4 rebuilds, and seven tests read it. Problems already
  lists the same problems.
- **The layout is kept per scenario file:** `layout.ini` keeps one group
  per file. The group is named by a SHA-256 of the file's resolved path,
  and its `path` entry names the file for whoever reads it. Each group
  holds:
  - the dock state (visibility and sizes);
  - whether the rail is collapsed;
  - the six main splitters (scenario tree, mission sequence, plots and
    their side, timeline, compare).

  It is saved when another scenario opens, on Save and on close. A file
  without a layout of its own keeps the layout shown: a new project starts
  from the last one. The window-wide layout is kept as before, for a new
  window.
- **The saved layout's version is 3:** the docks changed (Problems at the
  bottom, Explain its own dock), so a layout saved by M2a is ignored once.
- **The keyboard walk:**
  - Tab goes round the whole window and comes back to where it started
    (47 stops with Home shown).
  - The arrow keys move along the rail's areas, as in any group of
    exclusive buttons, and Space or Enter opens one.
  - The Problems table no longer holds Tab (`setTabKeyNavigation(False)`);
    the walk found that trap.
  - The Tab order follows the order the widgets were made in: rail,
    status bar, panels, top bar, area. A deliberate order is M9's
    accessibility pass.
- **The theme switch is not under 100 ms; the criterion moves to M9.**
  Measured on this branch, offscreen, on template 23:
  - 0.42–0.47 s on a new window (1508 widgets);
  - 0.73–0.84 s once every page has been visited (2529 widgets);
  - M1 measured 0.51–0.55 s and 2.4 s.

  Nearly all of it is Qt's `setStyleSheet`: 141 ms to clear the sheet,
  245 ms to set it. Setting it without clearing first takes 2.8–3.0 s.
  The Python redraw handlers take 1 ms. Under 100 ms needs fewer widgets
  alive: pages built when first shown, which the rebuilds of M4–M8 bring.
  M9's performance pass holds the criterion, with these values.

## A mission from scratch (2026-10-21)

The user: "why can't a user create a new blank project completely from
scratch in the tool? that is like one of the most important features to
have." It could (File > New Scenario), but nothing pointed to it and an
empty scenario showed only a red "needs at least one spacecraft". The
user's decision on the mode: "start with orbit only first, but it should
be clear to the user, that this is not the only option. The user shall
understand the full capabilities of the tool and shall not feel
completely lost."

- **A blank scenario starts in Orbit only,** at start-up and after File >
  New. The schema's default stays `full_attitude`: files without the
  field open as before.
- **"Start from scratch" is the Templates page's first choice:** the
  page where the app opens, and where people look for a way in.
- **The guide is on the Scenario page,** between the epoch and the
  description: a blank scenario's description is empty, and the guide is
  what to read there. It is open for a scenario without spacecraft and
  folded for one opened from a file, which keeps a template's
  description in view.
- **State as text in a status pill** (*Needed* caution, *Done* normal,
  *Optional* off): colour never alone (design rule 1).
- **"There is more" lists areas, not every option,** each with a button
  to where it is set, so the list stays short and each line leads
  somewhere.

## macOS removed (2026-10-21)

The user's decision: "please remove macOS completely and entirely, nobody
needs it." SpaceMissionStudio supports Linux and Windows only.

- **CI and releases:** the macOS row of the `platforms` job and the
  release workflow's macOS job are gone. Basilisk's own workflows lost
  macOS too (the user's decisions of 2026-10-21, after #92's checks
  waited on macOS runners that never came: "remove the macOS jobs from
  the framework workflow too", then "I dont want any macOS workflows
  left whatsoever"). The "Pull Request" workflow has no macOS
  build-and-test jobs; its `docs` job, the merge workflow's docs
  deployment and the canary build run on `ubuntu-24.04`, the docs action
  installing Doxygen and Graphviz with apt instead of Homebrew; the
  nightly, optional and publishing wheel workflows build no macOS
  wheels. That drops the framework's only Python 3.9 (minimum version)
  test run on pull requests; Linux and Windows test 3.14. The framework's
  own documentation, which describes macOS installs and the PyPI wheels,
  is unchanged.
- **The app:** the macOS-only code is gone: Vizard's macOS download and
  its `.app` bundle handling. Code that is plain POSIX (the Unix-domain
  SIL socket, skipping hidden files such as `.DS_Store` in a batch
  folder) stays: Linux uses it, and it changes no result. The exported
  flight-software sources keep "Linux, macOS" for their Unix-domain
  socket: they describe where the exported C code can run, and the export
  stays byte-identical.
- **Tests:** the two tests of the removed `.app` bundle handling now
  check that such a path is started as given, and the download test that
  there is no macOS download (`docs/ui/TEST_CHANGES.md`). No test is
  skipped or removed. No test had a macOS-only branch otherwise; comments
  that explain a test's set-up by what the macOS CI runner did keep that
  history, since the set-up still guards the other platforms.
- **Documents:** current statements of platform support say Linux and
  Windows. Dated records (HISTORY, earlier CHANGELOG entries, the audits
  and the SRelD's past known problems) keep what was true then.

## Self-contained installers (unreleased)

The user's request (2026-10-20), after the 1.1.0 setup program stopped
with "SpaceMissionStudio needs Python 3.11 or later, which was not found
on this system": make the installers self-contained, Linux too. macOS
has no installer, so it keeps the install script.

- **One private Python for both installers** (`packaging/bundle_python.py`):
  python-build-standalone's relocatable CPython, the same source on Linux
  and Windows, pinned by release and SHA-256 (the digests published for
  release 20261013). Python's own Windows "embeddable" package has no pip
  and no Linux counterpart.
- **CPython 3.11** (3.11.17): the version CI tests the app with.
- **Built, not installed, with the network:** Basilisk, the wheel and
  every package are installed into it when the installer is built, with
  `constraints.txt`; the installers only copy files. `SPACEMISSIONSTUDIO_RUNTIME.json`
  records what went in.
- **The support data goes into `site-packages/supportData`,** the folder
  Basilisk's own `dataFetcher.find_local_support_data()` reads before its
  download cache. No environment variable, no launcher wrapper, and no
  change to Basilisk (a data folder next to it, read by its own lookup).
  A file a user later downloads still goes to the user's cache.
- **The Earth orientation files** go into `earth_orientation.SYSTEM_DIR`
  (the install-wide folder), as the old installers fetched them, but at
  build time: they are as current as the build. A user's own newer files
  (`DEFAULT_DIR`) take precedence, as before. Their manifest's absolute
  paths are rewritten for the install folder (at build time for the
  `.deb`, by the setup program on Windows), with no engine change.
- **No downloads while installing:** `postinst` only removes the venv of
  packages up to 1.1.0; the setup program's Python check is gone.
- **The `.deb` is `amd64`,** with every file a package file (launcher and
  icon included), and `Depends` on the desktop libraries Qt loads and
  glibc 2.34 (PySide6 6.11 wheels are `manylinux_2_34`).
- **Bytecode names the installed files:** compiled for
  `/opt/spacemissionstudio/python` when the `.deb` is built, and for the
  chosen folder when the Windows setup runs (that folder is not known when
  it is built); hash-based and unchecked, so file times do not matter.
- **xz for the `.deb`, LZMA2 for the setup program:** the smallest files
  for a 1.6 GB install.
- **`install.sh` and `install.ps1` stay as they are** (a venv with the
  computer's Python): they install from a checkout and cover macOS.

## M1 Foundation (released in 1.1.0)

### Release

- **M1 ships in 1.1.0.** The user chose on 2026-10-20 to publish 1.1.0
  from `develop`, which holds M1, instead of from the commit before it
  (`b064bb9ef`). The version stays 1.1.0; the overhaul's later milestones
  and the version 1.2.0 (plan §9, Q7) follow.

### Carbon removed

- **The IBM Carbon theme (g10 and g100 colours, IBM Plex, square
  corners, filled fields with a bottom rule) is replaced** by the brief's
  token table, Inter and JetBrains Mono, Lucide icons, 6 and 8 px radii
  and 1 px borders. The brief requires it. `gui/theme.py` became the
  package `gui/theme/`. Carbon stays in git history, in HISTORY
  and in the CHANGELOG entry of 1.0.0.
- **The older role names stay readable** (`theme.PALETTE["text_muted"]`
  and the rest), each mapped to one token (`theme/state.py`, `ROLES`):
  40 modules read them, and a rename alongside a restyle would hide real
  changes in noise. New code uses token names.

### Tokens

- **The brief's table is used verbatim** (`tokens.BRIEF`); no suite theme
  package exists yet (plan §9, Q6).
- **Changed to pass WCAG 2.2 AA** (`tokens.ADJUSTED`). OKLab lightness was
  moved in 0.005 steps until the value passed on every background it is
  drawn on (canvas, surface, raised, hover, selected); hue and chroma were
  kept:
  - light `text.muted` `#7C838D` -> `#666D77`: 3.83:1 on `bg.surface`;
  - dark `text.muted` `#7A828E` -> `#868E9A`: 4.12:1 on `bg.hover` and
    3.86:1 on `bg.selected`;
  - light status colours, which the brief gives for a dark background
    (2.5-1.6:1 on white), are split into an icon value (3:1) and a text
    value (4.5:1). Icons: `status.critical` `#FF4D4F` (kept, 3.25:1),
    `status.serious` `#E16F18`, `status.caution` `#BE8400`,
    `status.normal` `#00A45D`, `status.standby` `#3496D5`. Text:
    `status.critical.text` `#DA2331`, `status.serious.text` `#BD4E00`,
    `status.caution.text` `#9E6500`, `status.normal.text` `#00833F`,
    `status.standby.text` `#0077B4`;
  - the dark theme's status colours pass as the brief gives them, as icon
    and as text.
- **Text on the accent** is white in the light theme and the dark canvas
  (`#0B0D10`) in the dark theme: white on `#4C8DFF` is 3.2:1.
- **Derived tokens:** `bg.selected` is the brief's accent at 10 % (light)
  or 16 % (dark) over the surface; status and diff tints are the status
  colour at 7 % (light) or 16 % (dark), the most that keeps the status
  text on its own tint at 4.5:1 (at 10 % light it was 4.36-4.44:1); text
  selection is the accent at 22 % / 34 %; disabled text is
  `text.primary` at 38 % (WCAG exempts inactive controls); the accent's
  hover and pressed steps mix 10 % and 20 % of black (light) or white
  (dark).
- **Borders stay low-contrast** (`border.strong` on the surface is 1.5:1):
  the brief asks for "1 px low-contrast borders"; an input is also told
  apart by its fill, its hover edge and its 2 px focus ring, and
  `tests/gui/test_input_borders.py` keeps every input's edge visible.
- **Tooltips are raised surfaces** (`bg.raised`, a 1 px border), not
  inverse: one floating-element style for menus, popovers and tooltips.
- **No shadows:** Qt style sheets cannot draw them; floating elements get
  a 1 px border instead. A `QGraphicsDropShadowEffect` is left to the
  components that need one (M2).

### Chart palette

- **Eight colours per theme, searched in OKLCH and checked with the
  data-visualisation palette validator** (`theme/palettes.py`). A first
  search that also kept the hue bands of every status colour out found no
  eight-colour set; the rule became "at least Delta E 8 from every status
  colour (icon and text values) and from the accent", which keeps a
  series from reading as a status while leaving enough hues.
  - light on `#FFFFFF`: `#AE59B4 #8A3600 #6C25A4 #236400 #00A596 #5283FE
    #B80040 #005F93`; worst adjacent CVD Delta E 14.3 (protan), worst
    adjacent normal-vision Delta E 20.8, all >= 3:1;
  - dark on `#111418`: `#CA4ED3 #B36C0D #8B63B6 #458604 #00A794 #3163F1
    #DA185B #007CB1`; worst adjacent CVD Delta E 14.8 (deutan),
    normal-vision 15.2, all >= 3:1;
  - with all 28 pairs side by side (scatter of eight groups) two pairs
    fall below the floors in each theme: every chart keeps a legend.
- **The time cursor is drawn in the accent**, not in the error red: it is
  a selection, and red is reserved for critical.

### Type and icons

- **Fonts as TTF, not WOFF2:** Qt reads TrueType everywhere; its WOFF2
  support depends on the build.
- **Weights bundled: Inter 400/500/600, JetBrains Mono 400/500;** no
  italics (none is used).
- **Tabular figures:** `theme.numeric_font()` uses Inter with `tnum` on
  Qt 6.7+, JetBrains Mono on older Qt (`pyproject.toml` allows 6.6).
- **Lucide, only the 35 icons used.** The app's names map to Lucide's
  (`theme/icons.py`): Run `play` in the accent, Cancel `circle-stop` in
  critical, Monte Carlo `dices`, Check kernels `file-check`, Vizard
  settings `sliders-horizontal`, Launch Vizard `monitor-play`, 3D model
  `box`; steps `orbit`, `rocket`, `route`, `variable`, `git-branch`,
  `repeat`, `file-text`, `code`.
- **Icons are tinted when drawn** by a `QIconEngine` that reads the token
  each paint, so a live theme change needs no icon to be set again.

### Style sheet

- **One application style sheet, no per-widget sheets.** A widget picks
  its look with dynamic properties (`role`, `tone`, `badge`, `variant`,
  `series`; `theme.set_role`). The 106 `setStyleSheet` calls outside the
  theme became properties; one is left, the swatch of a colour the user
  picked (`palettes.swatch_style`).
- **No `QWidget { ... }` rule:** text colour, selection and the font come
  from the application palette and font. The rule made Qt restyle every
  widget on a switch for nothing (45 ms of the switch).
- **Group boxes are headings, not frames** ("no boxes inside boxes").
- **Rich text** in labels takes its inline CSS from `theme/richtext.py`
  and is rebuilt on a theme change where it holds colours.
- **Item colours** (list, tree and table rows) are set through
  `theme/items.py`, which records the token on the item so `retint`
  recolours a view after a switch.
- **The hard-coded-style test covers strings and font calls:** colours,
  CSS sizes and weights, font families and style sheets outside
  `gui/theme/`. Integer layout margins in code are out of its scope until
  M2-M8 rebuild the screens from components.

### Live theme switch

- **`apply_theme` clears the sheet, then sets the new one:** measured on
  the main window (1,216 widgets), clearing then setting took 210-290 ms
  where swapping one sheet for the other took about 1,000 ms; Qt builds
  the new rules once instead of diffing every widget against the old.
- **Measured** (same machine, same day, the code before M1 (`b064bb9ef`) and this change run in
  turn; `scripts/measure_ui_baseline.py` and a paired script):
  - a fresh main window with template 19 open (1,360 widgets): 0.51-0.55 s,
    against 1.31-1.44 s before M1;
  - in the baseline script's sequence (every page visited, a run done,
    the spacecraft dialog opened): 2.4 s, against 6.1-6.5 s before M1 (the
    plan's 3.8-4.0 s was measured on a faster day).
- **The brief's 100 ms is not met in M1.** The time is Qt re-polishing
  every widget, and most of them are hidden (1,049 of the 1,216 of a new
  window: pages and tabs not shown). M2 hosts the screens in lazily
  created areas; the criterion is carried to M2 with these values.
- **Tried and not taken:** setting the sheet on the main window instead of
  the application halves the switch (200-250 ms on the fresh window) but
  leaves parentless dialogs and tooltips unstyled; revisited in M2.
- **`theme.on_change` holds callbacks weakly** and skips a widget Qt has
  already deleted: a closed dialog's redraw would otherwise raise on its
  deleted children at the next switch (found by the full test suite).
- **Plots redraw after the switch returns** (a zero-time timer), so the
  switch does not wait for the web pages to reload.
- **System follows the desktop live:** with View > Theme > System, a
  change of the platform's colour scheme applies at once.

### Dependencies and outputs

- **No new run-time dependency.** Inter, JetBrains Mono and Lucide are
  files (`docs/THIRD_PARTY_ASSETS.md`). PySide6 and plotly keep their
  ranges (`>=6.6`, `>=5.0`): nothing new depends on a newer version, and
  pinning them is a release decision, not a restyle one.
- **plotly.js is not copied** into the package: the copy in
  `plotly/package_data/` is already bundled with a GUI dependency, offline
  (a second copy would add 4.8 MB).
- **Data exports are unchanged; plot images take the new look.** A PNG or
  SVG of a plot has always taken the theme in use; its data, axes and
  units are the same.

### Records

- **Test changes** are listed in `docs/ui/TEST_CHANGES.md` (plan §9, Q1).
- **`docs/DESIGN.md` is rewritten** for the new system; the Carbon version
  stays in git history.
- **`CLAUDE.md`** (in `SpaceMissionStudio/`) holds the design rules every
  later session follows.

## Decisions from the plan (§10)

- **plotly.js** comes from the plotly package (above).
- **No new runtime dependencies** (above); the licence report is
  `docs/THIRD_PARTY_ASSETS.md`.
- **Status colours:** the brief's Astro values, tuned only where the
  contrast test fails, each tuned value listed above.
- **Categorical plot palette:** 8 hues, validated for CVD separation on
  both surfaces, distinct from the status hues (above).
- **Recent scenarios** (M3) are stored in `QSettings` (organisation
  "AVSLab"): not a file-format change.
- **Run-start and run-end log records** (M5) are emitted by the GUI's run
  controller, not the engine.
- **`docs/DESIGN.md`** is rewritten in M1 (above).

## Legal groundwork, milestone M1 (2026-11-09)

The plan is `docs/legal/PHASE1_PLAN.md`. Not legal advice; a lawyer reviews
the risk register.

- **One tool decides what ships.** `packaging/legal/licences.py` lists every
  file of a package, assigns each to a component with a known licence and fails
  on the rest. Why: the older SBOM (`bundle_python.py`) records where packages
  came from but not which licence owns which file, nor whether a licence text
  travels with it.
- **An unclear licence is left out, not guessed.** A component the tool cannot
  read stays unknown and the gate fails until a person writes the entry with
  its evidence. Why: the project must not redistribute on an assumption.
- **Data with an open redistribution right warns; data a provider restricts
  fails.** `restricted` has no waiver without a recorded decision. Why: the ITU
  file is bundled today and ITU says reproduction needs written permission
  (`docs/legal/DATA_TERMS.md`, D1); the next Linux installer build stops until
  you decide.
- **The python-build-standalone library texts are vendored** in
  `packaging/legal/texts/` (with the source archive's SHA-256), and the bundle
  copies them to `licenses/`. Why: the `install_only` archive carries no text
  for OpenSSL, SQLite, libffi, Tcl/Tk and the others it links.
- **Windows ran the gate in `warn` mode** until a full Windows build listed
  its unclaimed files. Why: only the Linux build could be read here. Since
  2026-11-10 it fails like Linux: the first full Windows build with the
  Windows components reported only the warnings for the open data rights.
- **Wheel notices are generated and committed** (`THIRD_PARTY_NOTICES`),
  and CI fails when they are stale. Why: a hand-kept list drifts.
- **`tool.setuptools.license-files` is used** (deprecated in favour of
  `project.license-files`, which needs an SPDX `license` string). Why: the SPDX
  string arrives with the licence change in M2.

## Legal groundwork, milestone M2: the licence change (2026-11-10)

The owner asked to proceed on the recommended answers of
`docs/legal/PHASE1_PLAN.md` §12. Not legal advice; a lawyer reviews it.

- **EUPL-1.2 from the release after 2.6.0** (the brief's choice). 1.0.0 to
  2.6.0 stay ISC. Why: the brief; written for EU law, official in German.
- **Copyright line: "Copyright (c) 2026 0h3xn4"** (the GitHub account that
  owns the repository). Assumed, not given: the plan made no recommendation.
  Why: it names the licensor without publishing a real name; one constant
  (`spacemissionstudio/legal.py` and the header text) changes it.
- **The commit author `ohexna` is taken to be the owner** (plan Q3); the
  only other author is Claude.
- **Next version 2.7.0, in a release of its own** (plan Q1, recommended:
  its own minor release). Nothing is published by this change; the release
  waits for the decision on the ITU file (`docs/legal/DATA_TERMS.md` D1).
- **`LICENSE` is the SPDX list's text byte for byte**
  (SHA-256 `57fb42fb...68a4b4`); it equals the Commission's English text
  (`EUPL v1_2 EN(1).txt`, SHA-256 `b1e85ac8...24dd47d`) after removing the
  byte-order mark, CR line ends and trailing spaces. Why: plan Q4.
- **`LICENSE.de` is the Commission's German text, whitespace-normalised**
  (as published: SHA-256 `208705be...fe0dce`, BOM and CRLF; stored:
  `849b8890...65b5d67f`). Why: no other official source; the repository's
  whitespace hooks reject BOM-free CRLF text with trailing spaces, as for the
  JetBrains Mono licence before.
- **The header names only the file's own licence.** Its first version also
  said that earlier releases and Basilisk are ISC; ScanCode then read every
  file as "EUPL-1.2 AND ISC". Why: a scanner or a distribution must read
  one licence per file; the history is in README, CHANGELOG and the About box.
- **The new header keeps the old header's 16 lines.** Why: about 2,100
  `file.py:line` references in the audit and history records stay valid.
  The 65 files that had no header got one at the top.
- **No file was copied or adapted from Basilisk** (line-similarity scan of
  796 files against 2,442 upstream files; at most 13 shared lines, all
  Basilisk API calls; no file moved in from upstream). The flight-software
  source zip stays Basilisk's, unchanged, under ISC.
- **The flight-software templates keep their ISC notice.** Why: they are the
  text of the generated C project, and a generated output may not change
  without the owner's approval (`docs/legal/OBLIGATIONS.md`, proposal P1).
- **PEP 639 metadata, no licence classifier.** Why: setuptools 77 and later
  refuse a licence classifier beside an SPDX `license`; the build now
  needs setuptools 77.0.3 or later.
- **Help > Third-Party Licences** shows `LICENSE`, `LICENSE.de` and the
  notices found in the installation (`spacemissionstudio/legal.py`); a
  window of its own, like the manual. Why: the brief (1.1, notices in the
  product).

## Legal groundwork: the owner's answers of 2026-11-10

The owner answered the open questions of `docs/legal/PHASE1_PLAN.md`.
Not legal advice; the owner decided not to involve a lawyer.

- **Q1: `SECURITY.md` at the repository root and a sign-off line in the
  root pull-request template: yes.** Why: GitHub shows a security policy
  only at the root, in `.github/` or in `docs/`. Done in milestone M4.
- **Q2 (D1): the ITU-R P.676-13 data file is not bundled, and ITU is not
  contacted.** Why: ITU allows reproduction only with written permission,
  and the owner wants nothing to do with it. The app's own download command
  stays (it fetches from ITU on the user's request; no template uses it).
- **Q3 (D9): the installers leave out the GPL-only Qt modules, Tcl/Tk and
  `_dbm`** (`bundle_python.prune_unused`). Why: the app uses none of them;
  fewer licences to carry.
- **Q4 (D8): every release carries the Qt and PySide6 source archives**
  (`packaging/legal/qt-sources.json`). Why: the safest way to meet the
  LGPL-3.0's source obligation.
- **Q5 (P1): the generated C project keeps its notice unchanged.** Why: no
  lawyer; a generated output does not change without the owner, and the
  owner chose to leave it.
- **Q6: no copyright is claimed; the files name the licensor.** The line
  "Copyright (c) 2026 0h3xn4" (M2) is replaced by "Licensor: 0h3xn4
  (https://github.com/0h3xn4)" in every header, the About box and the `.deb`
  copyright file. Why: the code was written mainly by an AI model, and the
  owner does not claim copyright in it. German law protects only "persönliche
  geistige Schöpfungen" (§ 2 (2) UrhG) and computer programs that are "das
  Ergebnis der eigenen geistigen Schöpfung ihres Urhebers" (§ 69a (3) UrhG;
  both read on gesetze-im-internet.de, 2026-11-10); whether that test is met
  was not assessed. "Licensor" is the EUPL's own term (Article 1) for the
  person who distributes the Work under it; the EUPL's disclaimers
  (Articles 7 and 8) travel with the code either way.
- **Q7: no website and no hosting.** Why: everything must stay free of cost.
  Milestones M5 (website) and M6 (hosting) are cancelled; the GitHub
  repository is the project's only public page. No website Impressum or
  privacy text is needed.
- **No lawyer.** Items the plan marked "for a lawyer" stay open in the risk
  register, marked as the owner's accepted risk.

## Legal groundwork M4: the risk register (2026-11-10)

`docs/legal/RISK_REGISTER.md` holds R1 to R13 with facts, what was done and
what is open. Not legal advice.

- **Sign-off is checked for pull requests from forks only**
  (`spacemissionstudio-signoff.yml`, `scripts/check_signoff.py`). Why: a
  sign-off is a personal statement under the Developer's Certificate of
  Origin; the maintainer's own commits are written with an AI tool, and
  nobody may sign off on the maintainer's behalf.
- **Release files get a signed build provenance** (`actions/attest@v4`,
  Sigstore). Why: free for a public repository, and anyone can verify it;
  Windows code signing costs money, so it is only proposed (Q7).
- **Licence matching is case-sensitive on every system.** Why: on Windows
  `fnmatch` ignores case, and Tcl's pattern `lib/thread*` claimed
  `Lib/threading.py`.
- **The Microsoft C++ runtime in the Windows Python is a component of its
  own** (D10). Its redistribution status was open until the owner decided
  D10 on 2026-11-10: rely on CPython's statement in its Windows
  `LICENSE.txt`, so the status is `verified`. Why: that statement is the
  only text read, and relying on it was the owner's call.
- **`libtommath.dll` is pruned with Tcl/Tk.** Why: Tcl is its only user;
  this is within the owner's decision Q3 (D9).
- **Non-affiliation (W1) and no warranty (W2) are stated; the flight-use
  sentence (W3) is not** (`docs/legal/WORDING_DRAFTS.md`). W1 and W2 are in
  both READMEs and the manual's introduction, and W2 in the About box. Why:
  the owner approved W1 and W2 and rejected W3 on 2026-11-10; the brief
  allows legal text only with the owner's approval.
- **The author name and import paths in scenario files stay as they are**
  (proposal P2 in the register, declined by the owner on 2026-11-10). Why:
  changing them changes scenario files and CLI output.

## ECSS wording out of the compliance lists (2026-11-11)

- **Decision:** the ECSS requirement lists and the compliance matrix
  point to each requirement (standard, clause, ID) instead of quoting it.
  **Why:** "No ECSS document may be reproduced in any form without the
  explicit consent of ESA" (DATA_TERMS D3); a reference keeps the audit
  usable without a reproduction, and asking ESA was not wanted.
- **Not done:** clause titles (they would come from the standards, which
  are not in the repository); the CCSDS list (its terms are unread, D5);
  the wording in earlier commits (removing it rewrites history, the
  owner's call).

## A menu bar again, and readable drop-down lists (2026-11-12)

- **Decision:** the window has a menu bar (File, Edit, View, Go, Run,
  Tools, Help) built from the action registry (`gui/menu_bar.py`), beside
  the rail, the top bar and the command palette. **Why:** the owner asked
  for one ("I am missing something like this"); M2a removed it
  (2026-10-21) for the palette, which stays. Built from the registry, a
  menu item cannot disagree with its shortcut or buttons, and a test
  keeps every command in exactly one menu.
- **Decision:** View > Menu Bar can hide it, kept with the window's
  layout; Reset Layout shows it. **Why:** the shell without it was a
  deliberate design; those who liked it keep it at no cost.
- **Decision:** Edit > Settings... (`Ctrl+,`) is a new command. **Why:**
  the place people look for settings in a menu bar, and the common key.
- **Decision:** every combo box's list opens below the field
  (`combobox-popup: 0`), 12 rows high with a scroll bar, rows drawn by
  `QStyledItemDelegate` so the style sheet's row height, padding and
  hover apply, and a "Type to filter" field from 12 entries
  (`gui/theme/combo.py`, applied by the application style `AppStyle` as
  Qt polishes each combo box). **Why:** the owner found the lists
  "cramped and unintuitive, particularly with many entries"; measured,
  a 60-entry list covered the screen over its field with 24 px rows and
  arrow scrolling. One place fixes all 93 combo boxes, with no change to
  their values or signals; an editable combo box with a completer was
  not chosen, as it would let any text be typed.
- **Decision:** an optional reference file fetched only on request (the
  Eros files, ITU-R P.676-13) is "not downloaded" when absent, not
  "missing", and does not count as needing attention. **Why:** every new
  install showed three red "missing" files and "3 need attention" for
  data nothing used.

## Values as tables, and dialogs that fit their text (2026-11-12)

- **Decision:** several values of one thing are shown as a
  `ValueSheet` (name, value right-aligned in tabular figures, unit) or a
  `ValueTable`, never as a sentence of numbers; a design rule in
  `CLAUDE.md` and `docs/DESIGN.md`. **Why:** the owner: "raw text is
  visually always like noise. make the information clear and
  understandable. that applies to everything in the tool." First the 3D
  model editor's mass and surface summaries and the orbit-type switch;
  the rest by an audit of every screen, screen by screen.
- **Decision:** the command line keeps its plain lines
  (`model3d.principal_summary`); the editor's summary gives the same
  text for copying. **Why:** a terminal has no table widget, and scripts
  read those lines.
- **Decision:** every `QDialog` gets a minimum height equal to what its
  layout needs at its current width, on show and on each width change
  (`gui/theme/dialogs.py`, from `AppStyle.polish`). **Why:** Qt does not
  size a top-level window by its wrapped labels' height for width; the
  orbit-type switch showed one line of each paragraph and clipped
  buttons on the owner's desktop. One place fixes every dialog.

## Calm by default (2026-11-12)

- **Decision:** Home shows Home: cards with title and kind (the orbit
  and description in the details of the card picked, folded past the
  summary), card buttons on the card picked or pointed at, the side
  panels put aside and restored on leaving. **Why:** the owner: "a user
  easily could get overwhelmed by the amount of information that is
  dumped on them", with a screenshot of Home with every panel open.
- **Decision:** the status bar shows the problem count and only the
  entries that need attention; View > Status Bar: All Details, kept with
  the layout, shows them all. **Why:** the same; versions, frames and an
  "all OK" are reference, not news.
- **Decision:** repeated per-spacecraft notes are grouped, the names in
  the tooltip; the relative orbital elements are named by their effect.
  **Why:** the owner's screenshots: one note fourteen times; "the units
  make no sense here".

## Notes as lists, the remaining values as sheets (2026-11-15)

- **Decision:** notes, warnings and findings are a `NoteList`: one row
  each behind a Lucide icon (info, triangle, circle), the text wrapped
  beside it; past four, "Show n more". The text keeps the body colour,
  and the icon carries the status. **Why:** the owner: raw text "is
  visually always like noise"; the dash-led blocks on the budget, design
  checks, lifetime, model analyses and re-entry pages, and the "⚠" lines
  in Results and the scenario editor, were the remaining raw text.
- **Decision:** the sentences of numbers left are sheets: the budget's
  totals and inputs, the mass sum and launcher verdict (under their
  tables, not under every group), momentum per axis, casualty areas and
  risk, the spacecraft's model summary, products of inertia, and
  Settings' hosts. A text value in a sheet ("Fairing A") keeps the body
  font; numbers keep tabular figures. **Why:** the same, and CLAUDE.md
  design rule 4.
- **Decision:** a widget a component shows or hides is given its parent
  when it is made, never after. **Why:** a title label shown before its
  layout took it was a window for a moment and took the main window's
  activation (its shortcuts went dead in `test_panels.py`).

## Publishing a release automatically (2026-11-15)

- **Decision:** the tag workflow and the release workflow take a
  `publish` input (default off). With it, the release workflow
  publishes the release as its last step, only after every file was
  built, installed and run, checked against its checksum and attached,
  and only if as many files are attached as were built. **Why:** the
  owner, preparing 2.8.0: "Afterwards I want you to automatically
  publish." The draft-first default stays for a run started without
  it, and a push of a tag by hand (2.6.0 and 2.7.0 were public without
  files when published early, `releasing.md`).

## System Budget Studio becomes a feature (2026-11-17)

The plan, its overlap table and its phases are in
[`developer/system-budget-merge-design.md`](developer/system-budget-merge-design.md).

- **Decision:** one tool. System Budget Studio
  (`0h3xn4/system-budget-studio`) becomes a feature of SpaceMissionStudio,
  in the phases of the plan. **Why:** the owner; one set of inputs, and
  the budgets get SpaceMissionStudio's propagation (a tester of System
  Budget Studio 2.11.0 asked for high-precision propagation).
- **Decision:** SpaceMissionStudio wins every overlap. Where both tools
  compute the same thing, SpaceMissionStudio's model stays and System
  Budget Studio's is not ported; what moves is re-implemented on
  SpaceMissionStudio's data structures, with System Budget Studio's code,
  tests and reference cases as its specification. **Why:** the owner.
- **Decision:** the moved code is EUPL-1.2, with the usual SPDX header.
  It is re-implemented, not copied, so no Apache-2.0 notice is needed; a
  file ever copied as it is keeps its Apache-2.0 header and is listed in
  `THIRD_PARTY_NOTICES`. System Budget Studio's released versions stay
  Apache-2.0. **Why:** the owner holds the copyright of both tools and
  decided it (Q1).
- **Decision:** a one-way import opens System Budget Studio projects
  (phase 6); nothing is written back. **Why:** the owner.
- **Decision:** System Budget Studio is frozen at 2.15.1: fixes only
  until the merge is done, then a last release that points here and an
  archived repository. **Why:** the owner.
- **Decision:** CLAUDE.md's hard rule "UI only during the overhaul" is
  replaced: engine and format changes are allowed with a schema
  migration, unchanged golden files for the existing templates (unless
  the owner decides otherwise) and a decisions entry. **Why:** the owner
  (Q4); the merge needs schema version 5 and engine changes, and the
  thermal and operations features were already built as exceptions.
- **Decision:** the other answers of the plan (Q2, Q3, Q5, Q6, Q7): PDF,
  XLSX and DOCX reports are decided in phase 5; a Budgets area in the
  navigation rail; the "TBD" placeholder in the `budgets` section only;
  budget problems may show values; phase 1 builds on the IDM-CIC
  import's power modes. **Why:** the owner, 2026-11-17 (plan, section 7).

## System Budget Studio merge, phase 1: the core (2026-11-17)

- **Decision:** the choices of phase 1 are in the feature's own decisions
  file, [`developer/system-budget-decisions.md`](developer/system-budget-decisions.md):
  B-01 to B-14 from the design note, and B-15 to B-17 made while building
  it (a read-only place for the section in the spacecraft editor, items
  without power modes in the mass budget only, a placeholder with an
  empty source). **Why:** CLAUDE.md asks for a decisions entry with each
  engine or format change; the feature keeps its own, as thermal and
  operations do.

## Desktop integration: the icon plate and AppStream (2026-11-17)

- **Decision:** the app icon keeps its glyph and colours and gets a
  rounded-square plate `#0F172A` with a rim `#94A3B8` (2/64 of the size,
  1 px at least), as `docs/developer/windows-views-design.md` section 5
  says. The panel grid lines take the plate colour; the antenna takes the
  panel blue, because the old dark blue has 1.6 : 1 on the plate. **Why:**
  the design; the rim gives 5.15 : 1 or more on the dark panels, the plate
  15.0 : 1 or more on the light panels, the panels 3.45 : 1 and the body
  9.18 : 1 on the plate.
- **Decision:** the glyph's turned outline fills 85 % of the width inside
  the rim, and 95 % at 32 px and below. **Why:** the design says "about
  80 %"; rendered side by side from 0.80 to 1.0, 85 % keeps the large icon
  calm and 95 % keeps the small sizes readable.
- **Decision:** the Linux icons are rendered when the package is built
  (`icons.write_icon_theme`: PNGs of 16 to 512 px and an SVG through
  `QSvgGenerator`), as the 256 px icon was before; the Windows `.ico` is
  generated by `packaging/make_ico.py` and committed. **Why:** the `.deb`
  build has the bundled Python with PySide6 at hand; the Windows setup is
  built from the repository with Inno Setup. A test fails when the `.ico`
  and the icon differ.
- **Decision:** the `.ico` holds 32-bit bitmaps with alpha from 16 to
  128 px and the PNG at 256 px, not PNG entries at every size. **Why:**
  this is the layout every Windows version since Vista reads and that
  resource editors such as Inno Setup expect; the design's "PNG entries"
  would also work on current Windows, but with less margin.
- **Decision:** the AppStream component id is
  `io.github._0h3xn4.SpaceMissionStudio` (the owner's answer Q4); the
  desktop id stays `spacemissionstudio.desktop` and is the `launchable`.
  appstreamcli's only remark is the pedantic one about capital letters in
  the id, which Flathub's own ids have too. **Why:** the owner; dock
  favourites store the desktop id.
- **Decision:** the screenshots are four that `docs/images/` already has
  (Home, the Scenario form, the Timeline, a Monte Carlo batch, all
  1600 x 900), not new 1280 x 720 captures in `docs/images/appstream/`.
  **Why:** the task asked for existing images; they are the manual's
  screenshots, so they stay current, and a test checks their names and
  sizes.
- **Decision:** the metadata lists the 5 newest releases, each with the
  first paragraph of its CHANGELOG summary as plain text and a link to
  its release page. **Why:** the design; software centres show the newest
  few, and the first paragraph says what a release is for.
- **Decision:** the metadata file is CC0-1.0, with its own stanza in the
  Debian copyright file. **Why:** AppStream asks for a permissive
  metadata licence; the rest of the package keeps its own.

## Dialogs fit the screen (UI audit B1, 2026-11-17)

- **Decision:** `gui/theme/dialogs.py` limits a dialog's minimum height
  to the screen's available height less 64 px (`TITLE_BAR_ROOM`, two
  32 px steps of the grid), and shrinks a dialog that opens taller. Only
  the layout's own minimum can make it taller. **Why:** the audit's
  blockers UI-01 and UI-02; the available area excludes the desktop's
  panels but not the window's title bar, which is about 30 to 40 px.
- **Decision:** the screen limits the height only; a dialog keeps the
  width its code gave it. **Why:** the window manager places a wide
  window, and the Customize dialog is laid out for its width; narrowing
  it to an 800 px test screen made its cards scroll sideways with large
  fonts (`test_wizard_fits_without_sideways_scrolling_with_large_fonts`).
- **Decision:** `widgets.ScrollBody` is a frameless scroll area that asks
  for its content's whole size but has a small minimum height. **Why:** a
  dialog opens as large as before on a large screen and scrolls on a
  small one; the phasing-formation dialog (886 px) uses it.
- **Decision:** `EmptyState` moves from `budgets_area.py` to
  `widgets.py`; `budgets_area` imports it from there. **Why:** the model
  editor's Equipment tab needs it too (UI-29), and the repository has no
  `gui/components/` package.
- **Decision:** a material drop-down is 20 characters wide
  (`model_property_tabs.fill_material_combo`); its open list still shows
  each entry in full. **Why:** the longest entry made the part form
  750 px wide (UI-28).
- **Decision:** the Customize dialog gives every field label one width,
  the widest label's, on its one scrolling page (UI-47). **Why:** the
  audit asked for one label width per page; the dialog has one page.

## Breakout windows (2026-11-17)

The design is in
[`developer/windows-views-design.md`](developer/windows-views-design.md),
section 2, with the owner's answers at its end. The owner: "every
'bigger' feature inside SpaceMissionStudio should have its own breakout
window"; "it would be great if the 3D viewer/render would be a separate
window".

- **Decision:** one mechanism, `gui/breakout.py`, for Results › 3D View,
  Run › Thermal (the whole page) and the Budgets area (its tab widget).
  The live 2D map of PR-3 registers the same way. **Why:** one way to
  open, place, remember and bring back a view, and one set of tests.
- **Decision:** the same widget object becomes a window. It keeps its
  parent: it leaves its tab (`QTabWidget.removeTab` does not reparent) or
  its layout slot and gets the window flags. **Alternatives:** a new
  top-level window that takes the view as its child (the design note's
  first form). **Why:** a new parent makes Qt restyle every widget of the
  view under the application's style sheet. Measured offscreen: 50 to 70
  ms to move Budgets (431 widgets) into a new window, over the 50 ms of
  "Never freeze"; with the parent kept, 15 to 26 ms for Budgets and 4 to
  13 ms for the 3D View and Thermal. Nothing is copied or built twice: the
  web view, the scene, the live timer and the time cursor stay.
- **Decision:** the view's place shows a placeholder: "<view> is in its
  own window", **Bring Back** (primary) and **Show Window**. The tab keeps
  its index and text; the tab goes from the view to the placeholder
  directly, so no other tab is shown (and built) in between.
- **Decision:** the commands are "Open in Own Window" and "Bring Back".
  `Ctrl+Shift+D` (free in 2.11.0) moves the view shown; in a view's own
  window it brings that view back. **View > Own Windows** has it and one
  command per view ("Open 3D View in Own Window" or "Bring Back 3D
  View"); all are in the palette. Each view has an icon button at the end
  of its toolbar (Budgets: in its tab bar's corner) with the shortcut in
  its tooltip and an accessible name. Their palette category is their
  submenu's name, "Own Windows", as "Budgets" is for Tools > Budgets.
  **Why:** CLAUDE.md "Keyboard first"; the words say what happens, and
  "own window" is the one word for it everywhere. The category keeps the
  View commands as `test_workspace.py` lists them.
- **Decision:** two Lucide icons are added, `external-link` (open) and
  `square-arrow-down-left` (bring back), from the same `lucide-static`
  1.52.0 archive, its SHA-256 checked again
  (`docs/THIRD_PARTY_ASSETS.md`).
- **Decision:** a view's window carries the main window's global
  commands, Run and Cancel Run, and the commands of its area, not Go to.
  **Why:** `Ctrl+K`, `Ctrl+S`, `Ctrl+R`, `Ctrl+Shift+D` and, for Budgets,
  its `Ctrl+Shift+N`, `Ctrl+Del` and `Ctrl+Shift+C` work there; Go to
  would change the hidden main window. `Ctrl+K` opens the palette over
  the window it was pressed in.
- **Decision:** the window's geometry is kept per view in `layout.ini`
  (keys `breakout/<id>/geometry` and `breakout/<id>/maximized`). It is
  read with the layout at start, kept in memory while the app runs, and
  written with the layout at quit. It is used again only when the top of
  the window is on a screen that still exists; otherwise the window takes
  the saved size, centred on the main window. On Wayland, which ignores a
  window's position, only the size is used. **Why:** a write of the file
  on the GUI thread measured 50 to 220 ms here (the file lock and `sync`).
  The first version wrote it from a worker when the view came back. That
  still stopped the GUI thread: `QSettings.sync` keeps the interpreter
  lock while it writes (a 30 ms sync stopped a Python loop on the GUI
  thread for 36 ms), and CI measured one move at 146 ms. A crash now
  loses the windows' places since the start, as it loses the rest of the
  layout.
- **Decision:** the Windows CI job draws Chromium's compositor in
  software (`--disable-gpu-compositing` in its `QTWEBENGINE_CHROMIUM_FLAGS`),
  as it already drew WebGL (SwiftShader). The app's own flags do not
  change. **Why:** the runner has no GPU, and the compositor's Direct3D
  shared images lost WebGL contexts at random; after a recovery test took
  one away, no later 3D View in that process got one back, so a different
  set of WebGL tests failed in each run. The owner chose this
  (2026-11-18) over a deeper study on a Windows machine with a GPU.
- **Decision:** when a lost WebGL context comes back too early (no new
  context can start yet), the 3D View tries again 2 s later, five times
  in all, before it says that WebGL is gone. **Why:** on Windows a move
  to another window loses the GPU context, and the GPU process takes a
  moment to start again; giving up at the first try left the view
  without a picture for good (Windows CI, second round).
- **Decision:** every view opens docked at start, and no window opens by
  itself. When no scenario is open, and before the layout is saved at
  quit, every view comes back. Showing a view in its own window (a
  command, the palette, a live run) brings its window to the front and
  leaves the main window's area as it is. **Why:** "Calm by default"
  above. D-191 is a rule of System Budget Studio, not of
  SpaceMissionStudio (the design note, section 2).
- **Decision:** a detached Budgets area counts as shown (B-21, the design
  note's Q2): it is computed after an edit, and Remove and Copy as CSV
  act on it from either window. Its spacecraft picker goes with it, into
  the tab bar's corner, and comes back to the area's header. **Why:** the
  owner's answer to Q2.
- **Decision:** the 3D View's page handles a lost WebGL context: on
  `webglcontextlost` it stops drawing and asks for the context back; on
  `webglcontextrestored`, or after 2 s without it, it makes a new
  renderer and loads the same scene with the camera kept
  (`MV.load(MV.data, {keepCamera: true})`), with the frame and a thermal
  case's colours. **Why:** a `QWebEngineView` that moves to another
  native window can lose its context on some drivers (the design note's
  risk 1).
- **Decision:** a view in its own window has the `bg.canvas` background
  through a style-sheet rule on the property `breakout="true"`
  (`theme/qss.py`). **Why:** a tab page is transparent
  (`QStackedWidget > QWidget`), and a transparent window draws black.

## Ground tracks, stations and the live map (2026-11-17)

The design is in
[`developer/windows-views-design.md`](developer/windows-views-design.md),
section 3, with the owner's answers at its end (Q1 and Q3). The owner: "I
am missing the ground-tracks on the earth surface"; a station must be
clearly visible on the globe; the 2D map lives in the 3D View and can
open in its own window.

- **Decision:** the globe's ground track is on by default (Q1). It is
  solid where the spacecraft has flown and dashed where it is still to
  fly, split at the time shown. The dashes keep their length on screen
  at any zoom (6 px dash, 4 px gap). **Why:** the owner's answer; the
  split tells the past from the future without a second colour.
- **Decision:** a ground station on the globe is a 14 px glyph (a
  triangle on a mast, on a foot) with a 1 px dark outline
  (`palettes.STATION_OUTLINE_COLOUR`) and its name beside it. The glyph is
  an SVG in the page's overlay, placed as the labels are and hidden behind
  the Earth as they are. In contact it takes the line-of-sight colour.
  **Alternatives:** a `THREE.Sprite` (the design note). **Why:** the
  overlay draws it crisp at one size on screen at any zoom and pixel
  ratio, and the outline comes from CSS; a sprite needs a texture per
  colour and blurs when scaled. The Show menu's Stations switches the
  glyph, Labels the name.
- **Decision:** each station has a ring on the surface per spacecraft:
  the visibility circle of its elevation mask at that spacecraft's
  altitude now, Earth central angle `lambda = acos(R / (R + h) cos eps) -
  eps` (Wertz and Larson, *Space Mission Analysis and Design*, 3rd ed.,
  section 5.2), on the ellipsoid. It is drawn again only when `lambda`
  changes by more than 0.01 deg. It is the station's colour at 0.5
  opacity, and the line-of-sight colour at 0.95 while that spacecraft is
  in view (`station_visible`). **Why:** the design note; the station's
  colours, not status colours, because it depicts a thing.
- **Decision:** the 2D map (`gui/ground_map_widget.py`) is a Qt widget
  that paints, not a second web page. A worker paints the Earth image,
  the grid, the night side and the tracks into a `QImage` at device
  pixels; the flown part of a track goes on a layer the worker keeps and
  only adds to while the time moves forward. A long line is drawn in
  pieces of 256 points, because each Qt call holds the interpreter lock
  (about 1.5 ms a call, measured). The GUI thread draws that image and,
  on top, the spacecraft markers, the station glyphs, the visibility
  circles, the labels and the legend (a few ms; a test holds it under
  10 ms median). A resize waits 120 ms; a theme change repaints.
  **Why:** "Never freeze"; no second `QWebEngineView`.
- **Decision:** the map is equirectangular, 2 : 1, with geocentric
  latitude, the same as the globe's track (`scene3d.ground_track_deg`); it
  differs from geodetic latitude by at most about 0.19 deg, and the map
  says so. The image is the 3D View's own Blue Marble (2k, or 4k on a map
  wider than 2048 device pixels): no new asset, no new licence; the NASA
  credit is in the map's tooltip. A track is cut at the date line, at the
  latitude where it crosses. **Why:** the design note's risk 6.
- **Decision:** the map also shades the night side (from the Sun's
  direction at the time shown) and draws a 30 deg latitude and longitude
  grid with labels, and a legend (spacecraft colours; flown solid, to fly
  dashed). Its own **Show** menu switches tracks, stations, day and night,
  grid and labels, each on by default and remembered (`ground_map/<key>`).
  The night shade and the grid colours are depicted things, the same in
  both themes (`palettes.NIGHT_COLOUR`, `palettes.MAP_GRID_COLOUR`); the
  labels and the legend are on the theme's raised panels.
- **Decision:** the 3D View has a segmented control **Globe | Map |
  Both** (keys `G`, `M`, `B` in the view; **View > 3D View** and the
  palette: Show Globe, Show Map, Show Globe and Map), kept per user
  (`mission_view/layout`). It starts on Globe. Both is a splitter, half
  and half. With Map alone the globe's web view is not made. **Why:** Q3
  (the map inside the 3D View area); "Calm by default"; a web view only
  when it is shown. The tab names stay, so `test_workspace.py` and
  `test_live_run_3d.py` reach the 3D View as before.
- **Decision:** the map is a view of its own for `gui.breakout` (id
  "map", title "Map"), with its own **Open in Own Window** button. In its
  own window it shows **Play** and the time, since the 3D View's controls
  stay behind. Brought back while the 3D View shows Globe only, the 3D
  View switches to Both, so the map is seen where it came back to.
- **Decision:** `gui/live_scene.py: LiveScene` is the one consumer of a
  live run's feed (its `drain` removes what it returns). It drains 20
  times a second and, in one serial worker, builds the scene or extends
  it (`extend_scene`) and makes the page's `MV.append` JSON. It extends a
  shallow copy of the scene, so the scene the GUI thread holds stays
  whole. The globe sends the JSON; the map paints the new segments in its
  own worker. `LiveSceneBuilder` is gone; `LIVE_TICK_MS`, `LIVE_BATCH`
  and `LIVE_BATCH_STATES` stay importable from `mission_view_widget`.
  **Why:** the design note's risk 4 (`np.concatenate` grows with the
  run) and "Never freeze".
- **Decision:** no separate `Playback` class. The 3D View's playback (its
  timer, slider, LIVE state and the shared time cursor) stays the one
  clock, and the map follows it (`set_frame`, `set_live`,
  `set_playing`); the map's Play and End ask the 3D View. **Alternatives:**
  the design note's extracted `Playback`. **Why:** the simplest form; the
  map has no clock of its own, and the 3D View's tested playback is left
  as it is.
- **Decision:** `scene3d.Craft.path_times_s` keeps the time of each point
  of the path and the ground track (display data, in memory). The page
  gets it as `tt`, to split the track at the time shown. No output file,
  no golden file and no file format changes.

## Empty states everywhere (UI audit B3, 2026-11-18)

- **Decision:** `widgets.EmptyState` is the GUI's one empty state. B1's
  widget gets a compact form (`compact=True`: left-aligned, as tall as
  its lines, the title a heading; the full form keeps the middle of its
  area with a section title), more buttons (`add_action`) and a detail
  under the text (`add_detail`). `NoScenarioState` and
  `BreakoutPlaceholder` are subclasses of it. **Why:** the audit found
  five styles (UI-15); the repository still has no `gui/components/`
  package, so the widget stays in `widgets.py` (B1's decision).
- **Decision:** the old styles go: the "empty" label role and the
  `emptyState` label leave the style sheet, and the Problems panel, the
  Inspector, Compare, Show calculation, Home's template filter, History,
  Results › Overview, Plots, Dashboard, Output and 3D View, Run › Plan and
  the work areas without a scenario show an `EmptyState`. A `DataTable`'s
  own line inside a table and a `NoteList`'s or `ValueSheet`'s "none"
  line stay. **Why:** those are a line inside a component that is
  already there, not the state of a view; they are used in more than 60
  places.
- **Decision:** a list shows its empty state in its place
  (`widgets.EmptyStack`), and Edit and Remove are off until a row is
  selected. The ground station and spacecraft lists are as tall as their
  rows (`fit_rows`), with the free room below the buttons. The mission
  sequence (a tree) keeps the page's height, and its form pane hides
  while there is no step. The spacecraft list's Add is no longer the
  accent while the list is empty: its empty state's Add spacecraft is
  the action there, a secondary button. **Why:** UI-05; a tree's height
  changes as its steps open and close; one accent per view is batch B2's.
- **Decision:** while a list shows its empty state, the list's own Add
  and the buttons that need a row are hidden (`EmptyStack.hide_while_empty`):
  Add, Edit and Remove on the ground station and spacecraft lists, and
  the whole step row of the mission sequence. Other actions stay (New
  from template... and the three generators). **Why:** the first
  screenshots showed two Add buttons on each of these pages, one in the
  empty state and one just under it.
- **Decision:** Results › Plots shows its empty state over the plot page,
  which stays loaded under it (`QStackedLayout.StackAll`). **Why:** the
  page's size, its loading and its "drawn" signal stay as they were;
  `_empty_state_html` stays because `test_dark_theme.py` reads it.
- **Decision:** End of Life puts the results first (the empty state
  before an estimate, then the tiles, the badges, the notes and the
  plot) and the inputs below them in the existing `FoldSection`
  ("Inputs"), open at first. **Why:** UI-10; the plot is in view after an
  estimate without scrolling, and folding stays the user's choice.
- **Decision:** Run › Plan's empty state says what a plan is. With no
  operations section it offers Open Template 35 (opened as Home opens a
  template, with the unsaved-changes question); with one, Plan. The page
  no longer tells the user to edit JSON; the error after Plan still
  names Scenario › JSON, as the how-to does. **Why:** UI-22; template 35
  is the app's way to start a plan. A form that builds an operations
  section is out of scope for B3.
- **Decision:** Run › Design Checks shows "Not checked yet" with Check
  before the first check (the empty state's Check is a secondary button:
  the page's own Check stays the primary one). **Why:** UI-45; one accent
  per view is batch B2's.
- **Decision:** the Timeline without events hides the timeline, the
  table, the summary and the cursor line, and shows one empty state with
  the reasons as a note list. With events, the summary line is as before.
  The timeline draws nothing without rows; a table that the filters
  empty says so once. **Why:** UI-25.
- **Decision:** the Problems panel says "No scenario is open" while none
  is (`ProblemsWidget.set_scenario_open`, set by the window). The status
  bar's "No problems" chip is left as it is. **Why:** UI-24 names the
  panel; the chip counts problems and is batch B8's (the status bar).

## One primary action, stable headers (UI audit B2, 2026-11-18)

- **Decision:** the top bar's Run is the app's primary action. It is the
  one accent button of every view while a run can start. A page's own
  buttons are secondary: the Run area's Run, the Run of the History and
  Results › Overview empty states, Check on Run › Design Checks,
  Estimate on End of Life, Add Budgets Section and Add Item on
  Budgets › Equipment, a data table's empty-state action and Bring Back
  on a placeholder. **Why:** UI-03 found two or three accent buttons in
  one view. The audit's fix puts the accent on one command in one place.
- **Decision:** Home's Open template is the accent while no scenario is
  open; with a scenario open it is secondary
  (`LoadScenarioWidget.set_primary`). The work areas' New Scenario stays
  primary: it shows only while no scenario is open. **Why:** Home's job
  is to open a scenario. While none is open, Run is disabled and grey, so
  the view still has one accent.
- **Decision:** the Run area keeps its own Run button, now secondary.
  **Why:** `test_main_window.py::test_toolbar_actions_are_all_visible`
  requires Run in the Run area's header. Taking a command away from where
  users find it is the owner's choice.
- **Decision:** a disabled primary button is not counted as an accent.
  **Why:** the style sheet draws it grey (`bg.hover`, `text.disabled`).
  `tests/gui/test_primary_action.py` counts the visible, enabled buttons
  drawn in the accent, in every area, tab and Scenario page, with no
  scenario and with template 01.
- **Decision:** every area shows its header with its title, Home,
  Reports and Settings too. The header has a fixed height of 48 px
  (`theme.AREA_HEADER_HEIGHT`: a 32 px control and 8 px above and below).
  Its commands are one row (a `QHBoxLayout`, no longer a `FlowLayout`).
  When their names do not fit, the buttons show their icons only, with
  the names in their tooltips and accessible names
  (`AreaPage.squeezed`). **Why:** UI-17. A header without commands was
  hidden, and a wrapped row was taller, so the tab rows started at
  different heights. The navigation rail squeezes the same way (B-19).
- **Decision:** `AreaPage.title_bar` is the whole header and is always
  shown; `AreaPage.header` is its commands, hidden with the content while
  the empty state shows. **Why:** the title always says where the user
  is; `test_landing_page.py` checks that the commands give way to the
  empty state.
- **Decision:** the breadcrumb names the Reports tab ("Reports ›
  Exports"). Home, Timeline and Settings have one page, so their
  breadcrumb is the area name. **Why:** UI-17.
- **Decision:** the top bar's Save always reads "Save". The save state
  stays the subtitle's first part and gets an icon of its own before it:
  `circle-dot` for unsaved changes, `circle-check` for unchanged or
  saved, `file-plus` for not saved yet, in `text.secondary`, with the
  state as its accessible name and tooltip. **Why:** UI-36; a button's
  label says what it does. The subtitle already said the state. A status
  colour would make a normal state look like a problem.
- **Decision:** the run-mode button is as wide as its longest mode
  (`app_shell.SteadyToolButton`). The problem count moves to the start
  of the top bar's commands, so it takes its room from the subtitle.
  **Why:** UI-36. The count appears after an edit, and at the end of the
  row it moved Run under the pointer.
- **Decision:** a top bar narrower than 1040 px
  (`theme.TOP_BAR_COMPACT_BELOW`: 1280 px with the Inspector shown) shows
  the search field's icon and key ("Ctrl+K") only. **Why:** at 1280 px
  with the Inspector the subtitle had 29 px ("Un…"). Now the save state
  shows whole. The rule uses the bar's width only, so a mode or a count
  never changes it.
- **Decision:** Clear Time Cursor is enabled only while a scenario is
  open and a time cursor is set. It left `_SCENARIO_COMMANDS`. **Why:**
  UI-41.
- **Decision:** Run is enabled only when a run can start: no run going,
  a scenario open, and no error in the scenario's problem list
  (`ScenarioEditor.problems`, the list the Problems panel shows).
  Otherwise Run is disabled in the top bar, the Run area, the menu, the
  palette and Ctrl+R, and its tooltip and palette entry say why
  (`ActionRegistry.set_available`, `Command.unavailable`). The empty
  states' Run buttons follow it. Warnings do not disable Run, and the
  run-mode controls stay enabled with an error. `on_run` keeps its own
  check (`_cannot_run`). **Why:** UI-55. The editor computes the problem
  list on each edit already, so the check adds no work on the GUI
  thread. Picking a mode starts nothing.
- **Decision:** a disabled palette entry shows its command's reason when
  the command has one, else "Not available right now." **Why:** the
  palette says what the tooltip says. A reason for every other disabled
  command (UI-40) is batch B12's.
- **Decision:** Run › Design Checks shows one Check at a time, both
  secondary: the empty state's before the first check, the row's (beside
  the spacecraft) after it. **Why:** two Check buttons, one under the
  other, did the same thing; an empty list's own Add is hidden in the
  same way (B3, `EmptyStack.hide_while_empty`).

## Value sheets instead of sentences (UI audit B5, 2026-11-18)

- **Decision:** the scenario editor has no footer. Its "✓ valid" line
  and its plausibility warnings are gone. **Why:** UI-09. The Problems
  panel listed every error and warning already, the top bar and the
  status bar count them, and a field with an error is marked under it.
  No information shows only in the footer: `ScenarioEditorWidget.problems`
  holds the same errors and warnings, and the plausibility warnings are
  still computed only while the scenario has no error (UI-50 is another
  batch's).
- **Decision:** a status-bar message about a file names the file
  ("Opened 01_two_body_circular_orbit.json", "Saved mine.json"), elided
  in the middle to the room left of the permanent entries, and the whole
  path is the status bar's tooltip until another message replaces it
  (`MainWindow._show_file_message`). **Why:** UI-09. The path is the
  user's own; it stays out of the visible text, which clipped it. An
  error report that names a path (a save that failed) is left as it is.
- **Decision:** where the core makes a sentence of numbers that the
  window shows, it also gives rows of (label, value, unit), the unit in
  the code's spelling: `control_gains.default_gains_rows`,
  `scenario_explainer.orbit_rows`, `idm_import.ImportSummary.rows` and
  `findings`. The text forms stay as they were (`describe_default_gains`,
  the "Orbit" tile's value, `ImportSummary.lines()`), because the golden
  files, the command line and tests read them. `units.display_rows` turns
  the units into the window's ("N*m" as "N·m"). **Why:** UI-14; the
  golden files stay byte-identical.
- **Decision:** the control gains' sheet lists the applied K and P, the
  integral feedback (off), the mean inertia and the reference inertia;
  the reference gains and the scaling are its tooltip, computed from
  `control_gains`' constants. **Why:** one value per row, and the sheet's
  text stays within the 160 characters of a help label.
- **Decision:** the Overview's orbit tile is three tiles: the kind of
  orbit (Classical, SSO, Cartesian state, TLE), the inclination [°] and
  the altitude [km] ("From the centre" around a small body). A scenario
  with several spacecraft keeps its table. **Why:** UI-14.
- **Decision:** the inputs from the last run (Budgets › Propellant, End of
  Life) are a value sheet titled "From the last run" or "From the end of
  the last run": first "Run started" in ISO 8601 UTC with Z, to the
  second (`run_history_view.utc_text`), then a row per value with its
  unit, its source as the row's tooltip; the contributor hint is the
  sheet's note. `ValueSheet.set_rows` gained `tips` for the tooltips.
  **Why:** UI-14 (the heading printed "2026-11-17T18:49:48.737253+00:00").
- **Decision:** the IDM-CIC import preview is a value sheet (model
  version, project, configuration, body element, the number of elements,
  parts, point masses and meshes, the mass and the propellant [kg], a
  re-import's counts) beside a note list of its findings (left out,
  approximated, the margins in the file, the notes), in the same six
  lines' height, scrolling. The devices, properties and power stay on
  their tabs; the command line prints `lines()` as before. **Why:** UI-14
  and UI-02.
- **Decision:** Results › Overview shows `run_summary.overview_figures`:
  `summarize`'s figures with each spacecraft's orbital period [min] and
  altitude [km] after the run length. The period comes from the median
  semi-major axis (mean elements when recorded) and the run's GM; the
  altitude is the distance from the centre less the central body's
  equatorial radius (a sphere), one "Altitude" when its lowest and
  highest agree to the shown 0.1 km, else "Lowest altitude" and
  "Highest altitude". A small body has no altitude card. `summarize`
  itself is unchanged, so Compare, `run --explain`, the API and the
  golden files are too. Eclipses already had their cards when the run
  recorded the eclipse. **Why:** UI-20. "Lowest" and "highest", not
  "perigee" and "apogee": over a run with manoeuvres or drag they are the
  run's extremes, not one orbit's.
- **Decision:** every Overview card has the height of the tallest one.
  The battery's unit shows as "Wh" (`units` maps "W*h"); the figure keeps
  "W*h". **Why:** UI-20; the figures in files keep their spelling.
- **Decision:** the Problems panel is where a warning is written out.
  The shown run's warnings are Problems rows (`ResultsWidget.run_warning_rows`):
  their object the run ("Run 2"), their tooltip the warning's rule or,
  for a drift warning without a rule, the drift explanation; a
  double-click opens Results › Plots. Results › Plots keeps its
  provenance line and no warning line. The top bar keeps a count that
  opens the panel (`MainWindow.show_problems`, the method this code base
  has for it); the status bar keeps its count. **Why:** UI-37. Before,
  one warning showed in the footer, the top bar, the status bar, Problems
  and the plots page. The run's messages in the status bar ("Run 1
  complete", "Cannot run: ...") are left: they report a run, not a
  warning of the scenario.
- **Decision:** text the window shows names the user manual's section
  ("the user manual, section 6, "Thermal analysis"") instead of a file of
  the source tree (docs/models/..., SpaceMissionStudio/README.md,
  packaging/README.md), in the GUI, the network guard's refusal, the
  support-data error and the two schema comments the JSON page shows as
  help. The command line's texts, the calculation traces' references and
  the model choices' sources keep their paths: a test requires the
  command line's help to name docs/user-manual/command-line.md, and a
  trace's reference is a citation that files written by the app carry.
  **Why:** UI-43; an installed app has no source tree.
- **Decision:** the 3D View's note is one line (`app_shell.ElidedLabel`,
  now inside its margins), in the caption style: "Not to scale:
  spacecraft drawn 298,232× larger than they are, so that you can see
  them." in the whole-orbit and Earth-fixed views while the spacecraft
  are enlarged, the axis colours when following a spacecraft; the scene's
  notes after it and in full in its tooltip. It is hidden in the views
  from a spacecraft, whose name says what they show. **Why:** UI-51.
- **Decision:** the 3D View's page resizes its canvas when its host
  element changes size (a `ResizeObserver`), not only on a window resize.
  **Why:** UI-51. The canvas was sized while the page still had a scroll
  bar; the theme's CSS then hid the overflow and the host grew by 16 px
  with no resize event, which left a dark strip at the right edge.

## Labels instead of identifiers (UI audit B4, 2026-11-19)

- **Decision:** the label maps live in `gui/field_text.py`:
  `DEVICE_KIND_LABELS`, `GUIDANCE_MODE_LABELS`, `BODY_LABELS`,
  `AREA_LABELS` and `PARAMETER_LABELS`, with `kind_label`, `mode_label`,
  `body_label`, `area_label` and `parameter_label`. An unknown code (a
  plugin's parameter) shows as it is. **Why:** UI-08, UI-19; one place
  for the window's names of codes, beside the messages' field titles.
- **Decision:** the labels are the ones the app already uses. The device
  kinds are the IDM-CIC import's names (`idm_devices.KIND_LABELS`:
  "Star tracker", "Gyro / IMU", "Sun sensor", "Magnetorquer"), with
  "Thermal sensor" added. The guidance modes are the Overview's and the
  run summaries' names (`scenario_explainer.FSW_MODE_NAMES`, made
  public): `sunSafePoint` is "Sun pointing", not "Sun-safe pointing".
  The bodies take the manual's spelling ("Mars barycentre"), and Eros is
  "433 Eros", its title in `engine.small_bodies`. **Why:** the golden
  files hold the Overview's names, so they cannot change; one name for
  one thing across the window.
- **Decision:** a form shows the label and keeps the code as the item's
  data (`currentData()`, `Qt.UserRole`); the code is the item's tooltip
  ("kind: star_tracker", "fsw_mode: sunSafePoint"). A device's own name
  stays as the user wrote it, and a new device is still named after its
  kind's code ("star_tracker-1"). **Why:** the scenario file is written
  exactly as before; an engineer can still find the JSON key.
- **Decision:** the configuration parameters' names are a GUI map, not a
  new field of `config.registry.Parameter`. **Why:** the registry, its
  defaults file and the command line stay unchanged; a test checks that
  every registered parameter and area has a name.
- **Decision:** Scenario › Assumptions shows the key as a muted second
  line under the name (`Row.notes`, the monospace font, the secondary
  colour), not as a column. The rows are two lines high. **Why:** UI-19
  asked for "a muted line or column"; a key column made the table
  1165 px wide on a 672 px page at 1280 x 720 with the Inspector open.
  The name takes the width left; Value, Default, Unit and Source start
  at most 96, 96, 72 and 152 px wide and are elided, whole on hover and
  under the table.
- **Decision:** a model's name in Value or Default is left-aligned
  (`Row.plain`); a number and a list of numbers are right-aligned. The
  value stays the code the file takes ("ad10_equations"): it is what the
  Value field below the table accepts. **Why:** UI-19; the detail line
  names the models with their titles already.
- **Decision:** the `DataTable` changes apply to every table that uses
  it: no grid lines, left-aligned headings (a numeric column's right),
  group rows on `bg.canvas` and not selectable, bracketed units in the
  headings typeset (`units.label`). The copied TSV keeps the headings as
  written. **Why:** the design rules ("surfaces, not lines"); UI-19 and
  UI-49 named the grid lines, the centred headings and the heading row
  that looked selected. UI-27 and UI-33 (batches B9 and B7) gain the grid
  and heading part of their fix.
- **Decision:** the reference data panel is a `DataTable`. A status is a
  word with its status icon and ink: Present, Missing, Out of date, Not
  downloaded (`data_panel_widget.STATUS_SHOWN`). A kind starts with a
  capital in the window. A file without dates shows "–" under Covers;
  the column is hidden when no file has dates. Kind, File and Covers
  start at most 170, 200 and 200 px wide, elided in the middle and whole
  on hover, and the window opens 1120 x 480 px (it was 980 x 460).
  **Why:** UI-49; at 980 px the columns needed 949 px before Source.
  The inventory's statuses and kinds (`engine.reference_data`) keep
  their codes.
- **Decision:** `engine.reference_data` lists Basilisk's
  `AtmosphereData` files as "atmosphere table", not "SPICE kernel".
  **Why:** UI-49; they are the tabular atmosphere's CSV and text
  profiles. Only the window reads the inventory's kinds.
- **Decision:** "--" used as a dash in the GUI's strings and in the user
  manual's prose is an en dash with spaces; the Mission dashboard's "--"
  for no value is "–" (`mission_dashboard_widget.NO_VALUE`); the window
  title reads "SpaceMissionStudio – untitled". Comments, docstrings,
  command-line flags and code spans keep their hyphens. The help texts'
  first part is split at " – " or " -- " (`param_form.short_label`,
  `wizard_settings`, the editor's name check), so a message of the core,
  which keeps "--", still splits. **Why:** UI-34. The core's messages,
  which the command line prints and tests and golden files read, are
  unchanged; the Problems panel shows them as they are.
- **Decision:** the GUI writes units in their display form: "°", "m²",
  "kg·m²", "Wh", "N·m·s" in prose and in values beside a unit; a suffix
  made from a unit goes through `units.suffix` (`budget_widget._spin`,
  `model_editor_dialog._spin`, `roe_formation_editor._spin`, the
  navigation errors' rows, the value-mark note: "Edited (computed
  97.59°)"). Bracketed units in form labels stay as they are: the form
  typesets them, and messages name the field with them. `units` learns
  "W/m^2", "g/m^3" and "m per (m^2/kg)". **Why:** UI-35. Field names,
  JSON keys, the command line's output and the file formats keep their
  spelling; text the core makes (the pass summary's "peak 61 deg", the
  value-mark consequences' "deg/day") is unchanged.

## One form grid and page inset (UI audit B6, 2026-11-19)

- **Decision:** one page inset, `theme.PAGE_INSET` = 16 px
  (`SPACE["lg"]`), from a page's left and top edges, for every page of
  every area: each tab of Run, Results, Budgets and Reports, Home,
  Timeline, Settings, each page of the Scenario tree and the JSON page.
  `AreaPage` applies it (`shell.inset_page`, `inset_stack`; pages added
  later too); a page draws no margin of its own. **Why:** UI-16; 16 px is
  the area header's inset of its title, so a page's content lines up
  under the title. The pages had 0, 9, 12, 16, 18, 24 or 25 px.
- **Decision:** a page that scrolls itself is marked `INSET_INSIDE` and
  puts the inset inside its scroll area (the Run page, Overview, Home,
  the embedded spacecraft, ground station and Environment forms); the
  others get it around them, their tables and scroll bars inside it.
  The tab rows and the Scenario tree stay flush with the page's edges.
  **Why:** a scroll bar 16 px from the window's edge looks misplaced; the
  tab rows and the tree are navigation, not content.
- **Decision:** the Scenario area's first form is "General"; its page
  has no group title. The node is found by its item
  (`scenario_item`), never by its text, so nothing else changed; the
  manual and the user guide say General. **Why:** UI-52 ("Scenario" was
  the area's title, the node and the group's title); "General" is the
  usual name of a document's first settings page.
- **Decision:** the Scenario tree is as wide as its longest node needs
  (its indentation, text, padding, frame and scroll bar), between 170 and
  340 px (`theme.PAGE_TREE_WIDTH`), as the tree's minimum width, measured
  with the font in use. "Power / propulsion / link budget" keeps its
  name. **Why:** UI-18. Renaming the section would change the manual,
  the user guide, the flight-software export's traceability text and the
  tests that name it; the tree needs 287 px for it on Linux. A
  minimum width, not a start width: a layout saved with 220 px is
  restored at the width the names need.
- **Decision:** one form grid per page (`widgets.FormGrid`, installed by
  `finish_form`): the label column of every form of a page is as wide as
  the page's longest label needs, at most 224 px
  (`theme.LABEL_COLUMN_MAX_PX`); a longer label wraps onto a second line.
  The grid is measured from the forms' positions, so forms in groups and
  nested widgets line up; it follows the page (a section built, a group
  opened) on the next turn of the event loop. A grid inside another
  page's (the orbit widget's) leaves the line-up to the page's. A form
  inside another form's field keeps its own column. The labels may be
  QLabels or a parameter's include check box. **Why:** UI-26: separate
  QFormLayouts each sized their own label column. Without the cap, one
  label of 300 px ("sigma_BN (MRP, body B relative to EME2000 N)")
  pushed every field of Orbit / mass to the right.
- **Decision:** field widths: a drop-down list at most 320 px
  (`theme.FIELD_WIDTH["choice"]`), a number field at most 224 px
  (`["number"]`, the M4a value, moved to the theme), set by
  `limit_field_widths` for every field under a finished form. An entry
  longer than the drop-down list ends in "…" (`widgets.ComboBox`); the
  open list shows it whole. A button alone in a form row or a column
  keeps its own width at the left; rows with a button and a field get a
  stretch at their end. Text fields (a name, a path, the description)
  keep the form's width. **Why:** UI-26 (combos 770-960 px, "Look ahead"
  820 px, the LTAN 435 px, a button 880 px).
- **Decision:** Run › End of Life's numbers are `NumberField`s ("30
  years", "250 km", "0.000 kg"), and the page is a finished form. **Why:**
  UI-26 named it; its spin boxes were plain ones with a hand-made
  suffix.
- **Decision:** a disabled input's tooltip starts "Off:", says why and
  names what turns it on; `widgets.set_off_reason(widget, enabled,
  reason)` keeps the input's own tooltip after the reason and shows it
  alone while the input is on (`own_tooltip` changes it). Every input the
  test found off without one has one now: the five of the audit (Pace,
  Degree/order, Gravity from the shape model, the dry mass, centre of
  mass, inertia and facets a 3D model gives, the re-entry Estimate), the
  albedo check box, the space-weather fields of a model that does not
  read them, the atmosphere table, the comms-pointing Sun axis, Edit and
  Remove of the spacecraft and station lists, Scenario › Assumptions'
  value, Set and Reset to default, Run › Plan's Save plan... and Compare,
  End of Life's deorbit perigee and propellant, the re-entry density and
  Save..., and Reports › Flight Software's Export... and Open folder.
  The test needs no allow-list. A child of a disabled widget with a
  tooltip says why through it (Qt shows the parent's tooltip). **Why:**
  UI-42.
- **Decision:** the thermal editor's ten kinds of record are six tabs:
  Nodes, Faces, Couplings (conductors, heat pipes, radiative links), Heat
  loads (dissipation, heaters), Cases (the cases and the thermal Monte
  Carlo) and Solver (the environment and the solver). A tab of several
  kinds shows each under its heading. **Why:** UI-13: ten tabs needed
  about 930 px and were cut at "Mon"; six need about 430 px and fit with
  the Inspector open too. Sections in the page tree would need a third level
  of nodes under a spacecraft's section; a segmented control of ten would
  not fit either. "Couplings" and "Heat loads" are the thermal analyst's
  names (conductive and radiative couplings, heat loads).
- **Decision:** the thermal tables are the editable model/view grid of
  the GUI (`thermal_editor.RecordModel`, a `QAbstractTableModel` with
  `ItemIsEditable`, in a `QTableView`), not `DataTable`: every table is
  edited. No grid lines, numbers right-aligned in tabular figures, no row
  numbers, as tall as their rows (no inner scroll bar), the columns
  fitted to the page: each at its heading's and cells' width when they
  fit; else the cells keep theirs and the headings share the rest
  (elided, whole on hover); a table too wide even for its cells is scaled
  down. A list without a row shows its compact empty state with Add
  (`EmptyStack`). The table's API is `row_count`, `cell`, `set_cell`,
  `current_row`, `set_current_row`, `remove_current`, `add_record`,
  `set_records`, `records`. Generate, Conductance, the JSON view and the
  file are unchanged. **Why:** UI-13 (QTableWidgets with grid lines, a
  table scrolling sideways inside the page's scroll area).
- **Decision:** the third bodies stay a `QListWidget` of checkable items
  with the role `checklist`: no frame, the form's background, a row per
  body at the table-row height (`RowHeightDelegate`), as tall as its
  rows, no scroll bar. **Why:** UI-53; it looks like check boxes in the
  form, keeps the keyboard (arrows, Space) and the item data the tests
  and the code read. A `DataTable` with a check column would be a table
  of six rows in a form.
- **Decision:** Scenario › Monte Carlo is a top page (`_page(top=True)`):
  the switch and the line on what it does at the top, a stretch below.
  **Why:** UI-04.

## Settings page controls and keyboard table (UI audit B7, 2026-11-19)

- **Decision:** a command on a page looks like the control it is. A
  choice of a few is a segmented control (`widgets.SegmentedControl`), an
  on/off command a check box (`widgets.ActionCheckBox`), any other
  command a framed push button (`widgets.ActionButton`). Each is bound to
  its registry `QAction`: its state follows the action however it is run
  (a shortcut, a menu item, the palette), its tooltip is the action's,
  with the shortcut, and `defaultAction()` gives the action as a tool
  button's does. **Why:** UI-11. Settings showed its commands as
  frameless `QToolButton`s that read as plain text ("Theme: System",
  "Reference Data"), and a selected theme looked like a hovered word.
- **Decision:** Settings › Appearance › Theme is a segmented control
  System · Light · Dark. Its segments are the three theme commands, so
  View > Theme, the palette and the control agree. A click on the theme
  in effect leaves it chosen. The segments are an exclusive button group:
  one Tab stop, the arrows move in it, as in the other segmented
  controls. **Why:** UI-11 asks for it; it is the look and the keyboard
  of Form · JSON and the run mode.
- **Decision:** Settings › Layout shows the five on/off commands as check
  boxes on three rows: Panels (Menu bar, Inspector, Problems), Status bar
  (All details) and Navigation rail (Icons only). Reset Layout is a
  framed button under them. The check box labels are short; the tooltip
  keeps the command's full name and shortcut. **Why:** the command names
  ("Navigation: Icons Only") repeat the row's label beside a check box.
- **Decision:** the commands in an area header are secondary buttons
  with an edge and a surface (`QToolButton[variant="secondary"]`: the
  push button's `bg.surface` and `border.strong`, `border.subtle` when
  disabled, the 2 px focus ring), at the compact height, the same size
  as before. They stay `QToolButton`s, so they still show their icon
  only when the header is short of room. No header button is the accent:
  the top bar's Run is the one primary action. **Why:** UI-11; a
  frameless tool button on the header's canvas read as a line of text.
  The top bar's buttons are unchanged: UI-11 names the area headers,
  and B2 set the top bar.
- **Decision:** Settings › Keyboard is a `DataTable` (Category, Command,
  Shortcut). The last column takes the width left, the others their
  content's; the headings are left-aligned; no grid lines; rows at
  `theme.ROW_HEIGHT` (26 px); the keys are a code column (JetBrains Mono,
  the secondary colour); Ctrl+C copies TSV. The table is as tall as its
  rows, so the page scrolls, not the table. The rows keep the registry's
  order (by category); the table does not sort, as before. **Why:**
  UI-33 (the columns ended at 438 px in a 910 px frame, a centred
  header, grid lines). The "Known gaps" list in `docs/DESIGN.md` no longer
  names the shortcut list.
- **Decision:** the Settings sections are forms on one label column
  (`widgets.finish_form`, B6's `FormGrid`): Theme, UI scale, Motion, Plot
  units, Network use, Author, Panels, Status bar and Navigation rail. A
  note (the network policy, the author's name, an error) is a row of its
  own under its field, in the field column, hidden while empty. It
  answers for its height at the width it has. **Why:** B6's rule for
  every form; Qt sized a wrapped label in a form row for a narrow guess
  (three lines for one), and the text floated in the row.
- **Decision:** `widgets.ComboBox` adds `SPACE["md"]` to its size hint:
  the room its painter keeps beside the text before it elides. **Why:**
  a field sized to its longest entry still ended it in "…" ("100 %" read
  "10…" in Settings › UI scale, "As fast as possible" read "As fast as
  poss…" on the Run page). A field at its maximum width
  (`FIELD_WIDTH["choice"]`) still elides a longer entry.

## Shell: top bar, panels, status bar and toasts (UI audit B8, 2026-11-19)

- **Decision:** the top bar spans the window under the menu bar. The
  window's menu widget (`QMainWindow.setMenuWidget`) is a header,
  `windowHeader`, that holds the menu bar and the top bar. The docks and
  the rail start under it. `MainWindow.menuBar()` returns the menu bar
  in the header, because `QMainWindow.menuBar()` would replace the header
  with a new, empty menu bar. **Why:** UI-06. The Inspector took the full
  height beside the top bar, and at 1280 px the subtitle read "Unch…". A
  `QToolBar` would also span the window, but the app has no toolbars
  since M2a (their overflow hid a button on one platform), and a test
  keeps it so.
- **Decision:** a new window narrower than 1440 px
  (`theme.INSPECTOR_MIN_WINDOW_PX`), or on a narrower screen, starts
  without the Inspector. Reset Layout follows the same rule. Ctrl+I
  shows it. The rule was a screen narrower than 1600 px. **Why:** UI-06.
  The audit asked that the Inspector not squeeze a window under 1440 px:
  it opens as an overlay, opens narrower, or starts closed there. Closed
  at the start is the simplest of the three and keeps the Inspector a
  dock. An overlay would cover the field the Inspector describes. The
  window's own first size is 1400 px wide, so a first start shows no
  Inspector, also on a wide screen. The app does not hide an open
  Inspector when the user makes the window narrower.
- **Decision:** the Inspector opens 320 px wide (`theme.INSPECTOR_WIDTH`;
  it was 380 px). **Why:** UI-56. Its labels and a wrapped line of help
  fit 320 px. 380 px held one line of placeholder text.
- **Decision:** an embedded Scenario form that scrolls itself (the
  Environment form, a spacecraft's sections) keeps its scroll areas as
  wide as the page. The form inside each scroll area is capped at
  `CONTENT_MAX_WIDTH_PX` and keeps the left edge
  (`scenario_editor._cap_form`), as on the Run page. A form that does
  not scroll (a ground station) is capped whole, as before. **Why:**
  UI-56. The cap was on the whole form, scroll bar included. At 1920 px
  the scroll bar stood 960 px into the page, and a 220 px strip that
  belonged to nothing lay between it and the Inspector. The form keeps
  its width; the blank is now part of the page, and the scroll bar sits
  beside the Inspector.
- **Decision:** the layout version is 6. A layout saved with version 5
  is ignored, and the window opens with the default layout. **Why:** the
  docks have their own title bars and the Inspector a new width. An old
  layout would keep the 380 px Inspector. `restoreState` refuses another
  version without an error (a test opens a version 5 layout).
- **Decision:** each dock has its own title bar, `app_shell.DockTitleBar`:
  the title (it follows the dock's title, "Problems (3)"), then Float and
  Close as compact tool buttons (28 px) with 16 px Lucide icons. Float
  uses `external-link` and reads Dock (`square-arrow-down-left`) while
  the panel floats, the icons of a view's own window (`gui.breakout`).
  Close uses `x`. The tooltip and the accessible name name the panel:
  "Float Inspector", "Close Inspector (Ctrl+I)". The buttons take Tab
  focus and Space. **Why:** UI-39. Qt's own buttons were about 10 px
  and had no tooltip. No new icon file is needed.
- **Decision:** a toast sits in the work area, the main window's central
  widget: at its bottom right, above the status bar and a docked
  Problems panel, left of the Inspector. Its stack moves up 4 px at a
  time until it covers no control (a button, a field, a drop-down list,
  a tab bar or a label with a link, with 4 px to spare). With no free
  place it stays at the bottom. It looks again when the window or the
  work area changes size, and every 150 ms while a toast shows. A click
  on a toast goes to the widget under it. A toast is as wide as its text
  on one line, at most 360 px. **Why:** UI-54. The "New blank scenario"
  toast covered the guide's "Mission sequence" link at 1280 x 720. The
  toast was placed before the page it announced was shown; the check
  runs again after the page is laid out and while the toast shows, so a
  page laid out or scrolled later does not end under it. Scroll bars,
  tables, text areas and plots are not avoided: they are areas, and a
  click goes through the toast to them. A toast has nothing to click.
- **Decision:** every status-bar message goes through
  `feedback.show_status`: it is elided in the middle to the room left of
  the permanent entries, and the whole text is the bar's tooltip while
  it shows. `report` uses it, and so do Opened and Saved, which name the
  file only (B5). **Why:** UI-09. A report that named a long path
  ("Exported the mission output to /…/output.csv") was clipped at the
  first entry, so the file name was lost. The middle elision keeps the
  start and the file name. A report keeps its path in the text, and the
  toast and the Log keep the whole message (B5 left error reports so).
- **Decision:** the status bar's run state chip ("No run yet") and its
  problem count ("No problems") show only while a scenario is open.
  **Why:** found in the B7 review; they say nothing when no scenario is
  open. The reference data, Basilisk and Earth orientation entries stay:
  they are about the installation.
- **Decision:** the top bar's Undo, Redo and Save are secondary buttons
  (`variant="secondary"`), as the area headers' commands since B7. Run
  stays the one accent button. **Why:** found in the B7 review; they
  read as frameless words beside the framed area commands.
- **Decision:** the style sheet sets `qproperty-indent: 0` on section
  titles (`QLabel[role="section-title"]`, `QLabel#sectionTitle`).
  **Why:** found in the B7 review. A title's vertical padding gives the
  label a frame, and a label with a frame and the default indent (-1)
  indents its text by half an "x" (4 px). "Appearance" started 4 px right
  of the line under it. A group box's title already started at the page
  inset; its glyphs are bolder, about 1 px.

## One table style, no cut headings (UI audit B9, 2026-11-19)

- **Decision:** Reports › Exports and the Reference data window fit
  their columns to the view's width (`DataTable.set_fit_width`,
  `data_table.fit_widths`). Each column gets its content's width when
  all fit. Else the widest columns are cut to one width, never below
  their heading's width, and their texts are elided. **Why:** UI-27. At
  1280 px the Exports table scrolled sideways and its last column was
  out of view. Cutting the widest columns to one width keeps the short
  columns ("Last written", "Default destination") whole. Proportional
  shrinking would elide every column. The Reference data window had its
  own pixel caps per column (B4); the shared rule replaces them.
- **Decision:** a cell whose text is elided shows the whole text on
  hover. A cell with its own tooltip keeps that tooltip. **Why:** UI-27
  asks for elided text with a tooltip. One delegate does it for every
  `DataTable`, so no view writes a tooltip per cell.
- **Decision:** the elision of Reports › Exports stays in the middle, as
  in every `DataTable`. **Why:** the end of a "Made in" path is the
  button that makes the export ("… › Save PNG..."). The middle keeps the
  area and the button.
- **Decision:** the remark "The files are the same as in 1.1.0, byte for
  byte" over the Exports table is gone. The line now says what the table
  lists and how to open a view. **Why:** UI-27. The remark was a
  developer's note. The export tests keep the files byte-identical; the
  user needs no version number for that.
- **Decision:** a `DataTable` row is `theme.ROW_HEIGHT` (26 px) high, a
  row with a second line 26 px plus a line of the monospace font. Qt's
  own height was about 30 px. **Why:** the design rule is "table rows
  26 px"; Settings › Keyboard and the Budgets grids already used it.
- **Decision:** the kind of a support-data file comes from the class of
  Basilisk's registry it is in (`reference_data.SUPPORT_DATA_KINDS`):
  `EphemerisData` is "SPICE kernel", `AtmosphereData` "atmosphere
  table", and the other six classes have a name each. A class that is
  not named shows "support data file". **Why:** UI-49. B4 named four
  classes and called every other one a SPICE kernel. That was a guess:
  the atmosphere tables were SPICE kernels before B4, and a new class
  would be one again. A test checks that every class of the installed
  Basilisk has a kind.
- **Decision:** the status words of the Reference data window stay
  "Present", "Out of date", "Missing" and "Not downloaded" (B4), each
  with its icon. Covers shows "–" for data without dates and is hidden
  when no file has dates. **Why:** the audit asked for "OK" or "Needs
  attention" or similar words in sentence case; B4's words are more
  exact and already in sentence case. The SPICE kernels' own coverage
  is not read: that needs a SPICE reader in the GUI's inventory.
- **Decision:** the Problems panel's table has the DataTable look
  (`widgets.set_table_look(..., docked=True)`): headings on the left, no
  grid lines, rows at `ROW_HEIGHT`, and no frame of its own (the style
  sheet's `QTableView[role="docked"]`). Its sort indicator and severity
  icons stay. **Why:** found in the B8 review. The table had centred
  headings, grid lines and a frame inside the dock, a box in a box.
- **Decision:** a thermal table's column is never narrower than its
  heading as the style draws it (`QHeaderView.sectionSizeHint`). The
  headings are short, with the unit ("C [J/K]", "cp [J/(kg·K)]",
  "G [W/K]", "L [m]", "A [m²]", "Ac [m²]", "hc [W/(m²·K)]", "cp(T)",
  "k(T)", "G off [W/K]", "σ or half-width", "Tolerance [K]"), and name
  the field in full on hover. A table whose headings still do not fit
  scrolls sideways itself, every value whole; the page does not.
  **Why:** found in the B6 review. With the Inspector open at 1280 px,
  "Capacitance [J/K]" read "Ca…". The short headings make every table
  fit at 1280 px without the Inspector. With the Inspector, the
  conductors (twelve columns) and the nodes (ten) cannot fit even with
  one-letter headings, so they scroll. The heading's size comes from
  the style, not from a font measured in code: the style sheet's header
  font, padding and margins need about 34 px more than the text.
- **Decision:** the Flight Software card names the pointing mode by its
  label ("Pointing mode: Sun pointing"), from `field_text.mode_label`,
  the same labels as the spacecraft's FSW mode field. The code
  ("fsw_mode: sunSafePoint") is the line's tooltip. **Why:** a B4
  left-over, found in the B6 review.
- **Decision:** every other table takes the DataTable look through
  `widgets.set_table_look`: the Budgets grids, Run › History, the
  readouts, the scenario overview's table, the SIL comparison, the
  facet and data-handling editors, the model analyses' observers, the
  3D model's face properties and envelope, the IDM-CIC import's two
  tables and the input differences dialog. The tables whose cells hold
  controls (the face properties, the IDM-CIC import) keep Qt's row
  height. They stay `QTableWidget`s. **Why:** the batch's sweep. Grid
  lines and centred headings were the only differences that a small
  change fixes. Moving them to `DataTable` (copy, column menu, fitting)
  is a larger change for a later batch.

## Distinct series colours and display units in plots (UI audit B10, 2026-11-19)

- **Decision:** the categorical palette is new in both themes. The
  order is indigo, olive, brick, teal, magenta, violet, plum, orchid;
  each slot keeps its hue family in both themes.
  - light on `#FFFFFF`: `#4C32D4 #839A0D #922116 #0AA39C #B40677 #9780F7
    #7D4E9D #D042C9`;
  - dark on `#111418`: `#5B4AEA #929D03 #9D4B46 #15A8AE #BE1099 #B76CE9
    #72579D #C642D0`.
  **Why:** UI-12. Slots 1 and 3 (a plot's x and z) were orchid and
  purple: CIEDE2000 Delta E 18.8 in the light theme and 12.3 in the dark
  theme, and 2.8 in the dark theme with protanopia. The old palette was
  checked for neighbouring slots only. No reordering of the old eight
  colours passes an all-pairs check, so the colours changed.
- **Decision:** the floors. Every pair of the first six slots
  (`palettes.SHOWN_TOGETHER`) has CIEDE2000 Delta E 18 or more with
  normal vision, 10 or more with simulated protanopia and deuteranopia,
  and 7.5 or more with tritanopia (Machado, Oliveira and Fernandes 2009,
  severity 1.0, on linear sRGB). The first three slots (x, y, z) have 30
  or more, and 20 or more with each deficiency. Every colour is 3:1 or
  more against `bg.surface`. Measured minimums: normal 25.1 (light) and
  19.1 (dark); protan and deutan 12.3 and 10.4; tritan 10.3 and 8.1; x,
  y, z 36.6 or more with normal vision and 21.4 or more with each
  deficiency. `tests/gui/test_theme.py` checks the floors with its own
  CIEDE2000 code, which it checks against Sharma, Wu and Dalal's (2005)
  test data. **Why:** six is the most series a standard plot shows in
  their own colours: x, y and z, a quaternion's four parts, four
  reaction wheels, the event timeline's six kinds. A Monte Carlo plot
  draws its runs in one colour. CIEDE2000 18 is a difference that reads
  at a glance on a thin line. The deficiency floors are lower because a
  simulated deficiency at severity 1 removes one colour axis; the
  legend stays the second cue.
- **Decision:** the palette also passes the data-visualisation
  validator (OKLab, the same CVD model) in both themes: for adjacent
  pairs of all eight slots and for all pairs of the first six; the
  lightness band and the chroma floor too. The earlier rules stay:
  OKLab Delta E 15 or more between neighbouring slots, and 8 or more
  from every status colour and the accent (the search used 9, and kept a
  colour closer than 15 to a status colour only with a hue 15 degrees
  away). **Why:** the status colours take red, orange, amber, green and
  sky blue, and the accent takes blue. The search ran on an OKLCH grid
  with these rules, then took the best six for the light theme and the
  same hue families for the dark theme.
- **Decision:** the 3D View and the live map take the dark steps for the
  spacecraft in both themes (`palettes.depicted()`). **Why:** they draw
  on black space and on the Earth's image in both themes. The light
  steps are made for white: the new light indigo has 2.7:1 against
  black. Every dark step has 3.5:1 or more against black.
- **Decision:** a position (`position_N`) stays in m and velocity and
  delta-V in m/s in both Plot units choices. Altitudes and semi-major
  axes stay in km in the display units. **Why:** the owner's rule
  (HISTORY, "Result plots: titles/axes/legends ... a per-category unit
  policy"): "delta-V shall always be displayed in m/s"; "altitudes,
  semi-major axes shall be displayed in km"; "state vector elements
  shall be displayed in meters for position and m/s for velocity". The
  display units are the default, so a km position would break the rule
  for every user. UI-12 called the m axis a defect; the review found
  that the setting's name was wrong, not the plot. A first version of
  this batch showed position in km; it was reverted before the merge.
- **Decision:** the display choice is called "Display units (altitudes
  in km, °, h)" (it was "Display units (km, °, h)"). Its tooltip lists
  the units in full: altitudes, semi-major axes and distances in km,
  position in m, velocity and delta-V in m/s, angles in degrees, elapsed
  time in hours. **Why:** the old name promised km for every length. The
  new name is short enough for the 320 px drop-down list without "…"
  (207 px of text at the default font; the test checks it is whole).
- **Decision:** with the display units a body rate and a gyroscope show
  in deg/s and a wheel speed in RPM; "As recorded" shows rad/s. **Why:**
  the setting says angles in degrees. RPM is the unit of the wheel's own
  fields (`Omega_max`, the wizard's wheel biases). Small quantities keep
  m in both choices: the navigation errors, the relative semi-major axis
  and the ROE diagram's metres.
- **Decision:** the Mission sequence Output table takes the same display
  units as the plots but does not follow Plot units. **Why:** it is a
  table, not a plot; its CSV export is SI.
- **Decision:** the Thermal plots on screen follow Plot units on their
  time axis: hours, or seconds as recorded. Temperatures stay in °C and
  heat in W: the thermal CSV files hold them so. The exported SVG and
  PNG keep hours (T-31), byte for byte. **Why:** one choice for every
  plot; the exports stay fixed.
- **Decision:** a plot's axis title writes its unit through
  `units.axis_title`: "Inclination [°]", "Torque [N·m]", "Charge [Wh]";
  "[-]" stays for an axis without a name. The readout takes the same
  form. **Why:** the plots were the last place that showed "deg", "N*m"
  and "W*hr" (UI-35). Only the display changes.
- **Decision:** End of Life's altitude chart draws perigee and apogee in
  the first two categorical colours, adds "Re-entry altitude" (dotted)
  to its legend and titles its axis "Altitude [km]". **Why:** the
  perigee line was in the accent, which is for the primary action and
  selection only; the dotted line had no name; the axis said only "km".
- **Left as it is:** the Results plots' event bands take the timeline's
  kind colours at 16 % opacity, so a band can share a hue with a line.
  The bands are named in the band note and lie behind the lines. The
  timeline draws model-analysis, thermal and plan kinds in the accent.
  A nearly constant series (template 01's osculating inclination, which
  moves by 1e-11 degrees) gets tick labels such as "97.03000000000399":
  the axis shows no offset or exponent notation by an earlier user
  request. All three are listed for a later batch.

## Home, command palette, run pages, log and dialogs (UI audit B12, 2026-11-19)

- **Decision B12-1:** the window writes a path with "›" only. The
  strings of the Run page, the action tooltips and the Reference data
  card use "›". A command palette entry keeps "Category > Command" as
  its key (`PaletteEntry.label`) and shows it with "›"
  (`PaletteEntry.shown`). An engine message keeps ">"; the Problems
  panel shows it with "›" (`workspace_panels.window_path`). **Why:**
  UI-23 and UI-40 found ">" and "›" mixed. The palette's key is read by
  DESIGN.md's shortcut table test and about 60 test lookups; showing
  the key with "›" changes what the user sees and no test's way to an
  entry. The engine's messages are in the golden files and the command
  line, which stay as they are.
- **Decision B12-2:** Home's recent list holds the scenario files
  opened or saved, as before. A template opens unsaved (Save goes to
  Save As), so it is listed once it is saved; its card stays on Home.
  The empty state says so: "A scenario file you open or save is listed
  here. A template opens unsaved: save it (Ctrl+S) to list it." The list
  follows an open or a save at once. **Why:** UI-32. After template 01
  opened, the list said "No recent scenarios yet", which read as a bug.
  Listing the template would put a built-in file, which the app keeps as
  shipped, beside the user's files, and its card is already on Home.
- **Decision B12-3:** a template card has no buttons. It shows its title
  and kind and is as tall as they are. Open template in the details, a
  double-click or Enter on the card open the template. The details'
  second button is "Customize and open...": the wizard first, then the
  result opens unsaved. **Why:** UI-38. The card's Open and Customize...
  showed on the card under the pointer and kept their room on every
  other card, so the lower third of each card was blank, and they
  repeated the details' two buttons. The earlier reason for a Customize
  per card ("users missed a single Customize button gated on a
  selection") was about the old list, where the button sat under the
  list; the details now show the selected template's description beside
  the cards, with the button next to it.
- **Decision B12-4:** the selected card's edge is the accent, 2 px wide,
  the focus ring's width. **Why:** UI-38. The 1 px accent border on the
  selected surface did not show.
- **Decision B12-5:** a palette row shows the shortcut in a column of
  its own at the right, in the monospace font (`_EntryDelegate`), and
  under a disabled command the reason it is off, which is also its
  tooltip. The reason is the registry's (`ActionRegistry.set_available`),
  else the "Off:" line of the action's tooltip, else "Not available
  now.". The window now gives a reason for every command it disables:
  no scenario open, nothing to undo or redo, no run going, a run being
  cancelled, a run going, a view without a window of its own. **Why:**
  UI-40. The shortcut was joined to the name with spaces, and a
  disabled command was grey with no reason; most commands were disabled
  with `setEnabled` and no reason.
- **Decision B12-6:** a run's progress lines ("run_live: x% complete")
  are DEBUG records. **Why:** UI-31. About 60 INFO lines per run buried
  the records that matter in Run › Log. The status bar shows the
  progress; the log file takes DEBUG and keeps the lines. The command
  line's `run` uses `SimulationService.run`, not `run_live`, so its
  output is the same (checked with the two-body validation scenario).
  No test read the progress records.
- **Decision B12-7:** About is a small window of the app
  (`gui.about_dialog.AboutDialog`): the name, the version, the Basilisk
  version and the licence (a row each, the value in the monospace font),
  the licence lines and the Third-Party Licences and User Manual
  commands as buttons; Close is its default button. It is
  not modal and is kept when closed, as the manual and the licences.
  **Why:** UI-48. `QMessageBox.about` was a plain box in Qt's look, and
  a modal dialog is only for a destructive confirmation or a wizard.
- **Decision B12-8:** a confirmation keeps `QMessageBox.question`; the
  application style gives every message box the theme's status icons
  (`theme/style.py`, `MESSAGE_ICONS`): the caution sign for a
  confirmation and a warning, the critical sign for an error, the info
  sign for a note, 32 px. **Why:** UI-48. Qt's "?" icon is not the
  theme's. The style changes every confirmation of the app at once, and
  the 67 tests that answer `QMessageBox.question` keep their way to it.
- **Decision B12-9:** the Problems panel lists the plausibility warnings
  while the scenario has an error, under the errors. A "check not run"
  line is left out while there is an error. **Why:** UI-50. The
  warnings were computed only when the scenario validated, so they went
  with the first error. A check that cannot run on a scenario with an
  error says nothing of use until the error is fixed.
- **Decision B12-10:** Reports › Exports wraps its text columns
  (`DataTable.set_fit_width(wrap=...)`): a wrapped column is never
  narrower than its longest word, the time last written keeps one line,
  and each row is as tall as its tallest cell. **Why:** found in the B9
  review. With the Inspector open at 1280 px most "Made in", "Format"
  and "Provenance" cells were elided in the middle. The table is short
  (21 rows), so taller rows cost little, and every entry reads whole
  without hover.
- **Decision B12-11:** the Budgets grids fit their width
  (`EditableTable.fit_columns`, the B9 rule): long headings are two
  lines, the name above the unit ("Average" over "[W]", "Mass" over
  "source"), and the three grids under the equipment list share their
  row by what each needs (`EquipmentPage.fit_lower`) until the user
  drags a divider. Budgets › Power's tables fit their width too, with
  their long headings on two lines. **Why:** found in the B9 review. At
  1280 px the power modes and the power settings scrolled sideways in
  equal thirds of the row. Now no grid scrolls sideways at 1280 px, with
  the Inspector open or closed. Two cases can still scroll inside the
  table, never the page: a system mode grid with many items (one column
  each), and Budgets › Power's table of the items (twelve columns) with
  the Inspector open, whose headings alone are wider than the page.

## Thermal page values, studies and header (UI audit B11, 2026-11-19)

- **Decision:** the Summary tab stays a `DataTable` with every case and
  node, and gains a **Status** column (an icon and words: Within limits,
  Below or Above operating, Below or Above survival, No limits). The
  operating range is one column ("-30 to 50"). **Why:** UI-07 asked for
  each case's values with their margins and a status. Template 33 has 24
  case and node rows; DESIGN.md puts a long or sortable list in a
  `DataTable` and keeps `ValueTable` for a few rows. Survival comes
  first: a node outside its survival range is critical even when the
  operating range is also broken. The two range columns made the table
  scroll sideways beside the Inspector.
- **Decision:** the solution checks of each case (start, orbits to the
  periodic state, energy residual and throughput, half-step change) are
  a `ValueTable` on the Notes tab, one row per case, and the beta angle
  range is a `ValueSheet` beside it. The status line says only "Solved n
  cases.". **Why:** UI-07. These values were sentences of numbers in the
  status line and in the notes. Four cases are a few rows.
- **Decision:** a note that several cases share is shown once, after
  their names. A note that starts with its case's own name loses that
  name; a note that starts with another preset's name says "the cold
  environment". A case override is named by its parameter label ("cold
  safe mode: Dissipation avionics: power set to 15.0 W"). Units in the
  core's sentences go through the new `units.in_text`. **Why:** UI-07
  ("nominal: nominal:"); the cold note was shown twice, once for cold and
  once for cold safe mode. The core's notes and the files keep their
  text: only the window changes.
- **Decision:** one **Save...** button with a menu: Everything to a
  folder..., Temperature plot as SVG..., Temperature plot as PNG....
  The actions call the same `save` and `save_plot` as before. **Why:**
  UI-44 (three save buttons). A menu keeps every format one click away;
  a "Save..." dialog that asks for the format would add a step. The
  results' Export all... already uses a button with a menu.
- **Decision:** the findings count is a `badges.StatusBadge`: the
  status's icon and words on its soft tint, painted from the tokens and
  repainted on a theme change. **Show in Problems** is a plain
  (secondary) push button. It still emits `problems_requested`, which
  the main window connects to `MainWindow.show_problems`. **Why:**
  UI-44. The brief names `MainWindow.reveal_problems`; this app's method
  is `show_problems` (the status bar and the top bar use it), so no
  second name was added. From the Thermal page in its own window,
  `show_problems` now also brings the main window to the front, where
  the panel is.
- **Decision:** the study parameter is a drop-down list of the thermal
  model's parameters (`sweeps.default_parameters`, the ones Sensitivity
  varies), each by its record and field with its unit; the path is the
  entry's tooltip. The last entry, **Other parameter, by its path**,
  shows the old text field. **Why:** UI-30. The text field was the only
  way to sweep a parameter outside that list (`environment.albedo`, a
  node's capacitance), as a case's overrides do; the brief keeps an
  advanced path when a feature needs it. The labels keep the user's
  names ("Face array +y, side +z: absorptance").
- **Decision:** Heat flows: the table asks for its rows' height and the
  plot takes the rest, at least 160 px (`_FLOW_PLOT_MIN_PX`). Short of
  room the table gives way, down to two rows. At 1280 x 720 the table
  shows four of template 33's six rows (two before). **Why:** UI-21. A
  plot lower than 160 px has no readable axis.
- **Decision:** a heat-flow column that is zero for every node of the
  case is hidden; the header's context menu shows it again, and the
  section title's tooltip says so. **Why:** template 33 has ten
  columns. Their headings alone (two lines, the unit under the name)
  need 961 px; the page has 880 px beside the Inspector at 1280 px. The
  zero columns (radiation between nodes, heaters off) carry no
  information. The CSV files keep every column.
- **Decision:** `units.label` keeps a unit on a heading's second line
  ("Cold margin\n[K]"). **Why:** it joined a known unit back onto the
  first line, so a two-line heading was one line. The Timeline's
  headings were written with the unit on a second line for narrow
  columns and now show so.
- **Decision:** a record table's numeric columns are those that hold
  numbers. **Why:** the node and heater names were right-aligned as
  numbers.
- **Left as it is:** a sweep's table has a column per node and extreme
  (13 for template 33) and scrolls sideways at 1280 px. DESIGN.md keeps
  a table of numbers to compare whole, scrolling (Output, Monte Carlo).
  The status line's failure messages from the solver stay as the solver
  writes them.

### B11 follow-up (2026-11-19)

- **A tab never sets the thermal page's least width beyond its header row.** The page's own window must fit on a small screen beside the main window, also with Windows' fonts. A wide table without a scroll area takes an Ignored horizontal size policy instead. The design keeps scroll areas out of the thermal page (`test_thermal_views`).
- **A QObject that Qt calls back (an event filter, a timer) keeps no Python attribute** when only a Python attribute of another object refers to it. It reads what it needs from Qt: its parent, or a Qt property. The toast follower is the first such object.

## Small plot items (2.13.1, SRelD K-46, 2026-11-20)

The B10 section above left three points open; the UI audit added a
fourth. Only the window changes. The series, their columns, the CSV,
JSON and HTML exports and the golden files are unchanged.

- **Decision K46-1:** the Results plots' event bands and mode-change
  lines take one neutral token, `chart.band` (`text.secondary`: light
  `#50565F`, dark `#A1A8B3`), drawn at 16 % behind the lines as before.
  **Why:** a band in a series hue can be read as a line. A grey is the
  simplest colour that no series, status colour or the accent uses
  (`tests/gui/test_plot_items.py` checks it in both themes). The kind of a band is named by the
  Events buttons above the plots, which switch each kind; the Timeline
  keeps its colour per kind. The mode line is drawn solid and keeps 3:1
  against the surface (`CONTRAST_PAIRS`).
- **Decision K46-2:** the Timeline draws the model analyses', thermal
  limits' and plan's events in `chart.event` (also `text.secondary`),
  not in the accent. **Why:** the accent is for the primary action,
  selection and focus; the categorical slots 7 and 8 are too few for
  three groups, and the palette is never cycled. Each group has its own
  named row and check box, so colour is not the only cue. The time
  cursor stays in the accent: it is a selection.
- **Decision K46-3:** a Results plot's y axis includes, through
  Plotly's `autorangeoptions.include`, a span of at least `1e-6` of the
  largest value it shows, centred on the data
  (`results_widget._MIN_Y_SPAN_SHARE`). **Why:** the axis shows no
  offset or exponent notation (an earlier user request), so a series
  that moves by 1e-11 deg read "97.03000000000399". With the floor the
  labels have about seven significant figures ("97.03001"). A relative
  floor keeps real changes visible: 1e-6 of a 6,928 km semi-major axis
  is 7 m. Autorange stays on, so zoom and double-click still work, and
  the plotted values are the series' own.
- **Decision K46-4:** a reaction wheel's line, its readout row, its
  compared run's line and its Compare column are named after the wheel
  in the scenario (`engine.series_names.device_column_labels`: the
  spacecraft's `reaction_wheel` actuators in listed order, as
  `engine.service` records `wheel_0`, `wheel_1` ...). The main window
  hands the labels to the Results tab when a run starts, with the
  featured series; a compared run and the Compare tab read their own
  run's scenario. **Why:** the window should name the device the user
  named; the columns stay `wheel_N`, so the CSV files and the golden
  files do not change. Thruster and torque-rod columns keep their
  indices for now (not in the audit's list).
- **Noted:** a plot saved as PNG or SVG from the window is a picture of
  the window's figure, so it shows the grey bands and the wheel names.

## Small window fixes (2.13.1, 2026-11-20)

- **Decision:** a fitted `DataTable` without a sort indicator may squeeze
  a column to the heading's width as the style draws it
  (`sectionSizeHint`). The 12 px of the sort indicator count only when
  the table shows one. With room, a column keeps its old width. **Why:**
  Budgets › Power's table of the items and the thermal sweep table
  scrolled sideways at 1280 px. Of the fitted tables, none shows a sort
  indicator.
- **Decision:** Budgets › Power's table of the items writes every
  number's heading in two or three lines, the name above the unit, as
  the Equipment grids do (B12). **Why:** with one-line headings the
  twelve columns needed 988 px; the table has 879 px beside the
  Inspector. Two-line headings needed 821 px on Linux, and Windows CI
  showed that this was not enough there. With "Duty", "With margin" and
  "Peak with margin" on one more line they need 786 px on Linux.
- **Decision:** a fitted `DataTable` whose headings do not fit even at
  their least widths scrolls sideways, and its stretching column then
  keeps its whole width (Interactive mode). With room again, the column
  stretches. **Why:** in Qt's Stretch mode an overflowing table
  squeezed the stretching column below its heading (Budgets › Power's
  "Item" on Windows CI, PR #300).
- **Decision:** a sweep's heading is the node's name over its extreme
  and unit ("radiator" over "min [°C]"). The table keeps a column per
  node and extreme. **Why:** template 33's 13 columns needed 1257 px;
  the page has 1005 px beside the Inspector. Now they need 947 px. A
  table in rows of node and value was not chosen: it changes how users
  read a sweep. B11's "Left as it is" for this table no longer holds.
- **Decision:** Run › Thermal › Notes writes the solution checks with
  three significant figures and keeps a trailing zero ("4.90e+03").
  **Why:** `:.3g` dropped it, so one column had two and three figures.
- **Decision:** Home shows a template description's " -- " as " – "
  when it shows the text. The template files keep "--". **Why:** B4
  changed the window's own strings, not the templates; the golden files
  and the command line read the files. A name ("bus--avionics") and a
  flag ("--out") keep their hyphens.
- **Decision:** a thermal heading writes an energy unit "Wh"
  (`units.shown("W*h")`), as the other energy columns do. **Why:** B4
  (UI-35) chose "Wh"; the thermal headings had their own map.

## Background-thread crashes (SRelD K-44, 2026-11-20)

- **Garbage is collected on the GUI thread only** (`gui/background_threads.py`).
  The app turns the automatic collection off at start, and a timer on the
  GUI thread collects the generation that is due by the collector's own
  thresholds. **Why:** Python collects in the thread that passes the
  threshold, and the collection frees every unreachable cycle. A worker
  that parsed a file or wrote one so destroyed widgets of the GUI thread,
  and the process crashed (CI on Windows: an access violation in
  `_SpaceWeatherWarmUp`, "Garbage-collecting"). A script with a worker
  that makes dataclass rows crashed five runs in five on Linux, with the
  same frames; with the collector, none in four. Without it, 214 of 264
  collections during the warm-ups and a run of `two_body_validation` ran
  in worker threads.
- **The collector checks every 20 ms.** **Why:** between two checks the
  young generation takes all that the threads allocated, and one
  collection takes it all. At 100 ms single collections took up to
  91-189 ms; at 20 ms the largest generation-1 collection took 44-70 ms
  in three runs (the machine had a load of 13), and the largest pause of
  all was 50-54 ms (start-up's own `gc.collect()`). Without the collector
  the largest pause was a full collection of 112-219 ms. The check costs
  microseconds when nothing is due. **Trade-off:** a generation-1
  collection can hold the GUI thread up to about 70 ms, above the 50 ms
  rule. Before, a worker's collection held the interpreter, and so the
  window's Python code, for as long.
- **An explicit `gc.collect()` still runs where it is called.** The app
  calls it only on the GUI thread and in the Monte Carlo child process.
- **The tests collect on the GUI thread while a window test runs**
  (`tests/gui/conftest.py`), and give the automatic collection back after
  each one. **Why:** the tests without a window run with no event loop, so
  no timer would collect for them.
- **The start-up warm-ups and a run's first import of the engine hold one
  lock** (`FIRST_IMPORTS`). **Why:** the backlog asked for the warm-ups to
  be serialized. CPython's import is thread safe, and the crash was the
  collection, not the imports. The lock costs a run started in the first
  second at most the rest of the warm-up (under 1 s); one warm-up thread
  would have changed a test's expected threads for no gain.
- **Two more callbacks keep no Python attribute** (the B11 rule): the page
  tree's refit filter and the tool button icon keeper. No Python reference
  kept them; each now reads its parent (and the icon from a Qt property).

## Monte Carlo plan (2026-11-21)

Step 0 of the owner's item "make the Monte Carlo features useful". The
inventory, the gaps, the phases and the open questions are in
[`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md). No
code changed. The decisions below are defaults for phase A; an answer
of the owner to the plan's questions Q1 to Q5 replaces them.

- **Decision MC-1:** phase A is four items: per-run outcomes (A1),
  requirements with the probability of not meeting them (A2), reproduce
  one case (A3), and the draws of crashed runs (A4); about 11.5 hours in
  two pull requests. **Why:** together they answer the questions an
  engineer asks of a batch ("does it meet the requirement, how sure am
  I, which case fails, why") at the lowest cost; more dispersions (phase
  C) cost more and add nothing until a batch can be judged.
- **Decision MC-2:** a run's outcomes are its Overview figures
  (`engine/run_summary.overview_figures`), computed in the worker and
  returned through Basilisk's `RetentionPolicy.addRetentionFunction`
  (Basilisk 2.12.0) into the run file the app already reads. **Why:**
  the figures are tested and have calculation traces; a case then reads
  the same as a single run; no Basilisk change and no new file.
- **Decision MC-3:** the batch summary keeps format 1; outcomes,
  requirements and the draws of crashed runs are optional keys, and
  `run_table`'s default columns, `final_spread` and `summary_lines` do
  not change. **Why:** older versions still open a new batch, a new
  version opens an old one, and the golden files of templates 09 and 25
  stay byte-identical.
- **Decision MC-4:** requirements live in the scenario, as
  `monte_carlo.requirements`, with scenario schema version 6 and a
  migration that only sets the version, as B-01 did for version 5.
  **Why:** a requirement is shared with the dispersions it is judged
  against; the version step marks files that older versions refuse.
- **Decision MC-5:** the probability of not meeting a requirement is
  shown as k/N and as the exact one-sided Clopper-Pearson upper bound
  (Biometrika 26(4), 1934), computed by bisection on the binomial sum,
  registered as the model `monte_carlo.probability_bound`
  (`clopper_pearson`). The confidence is a required field of each
  requirement, with no default in the code. **Why:** the exact bound
  needs no table and no new dependency; a default confidence would be a
  number without a source (the plan's rule), so the user states it.
- **Decision MC-6:** a crashed run counts as not meeting every
  requirement and is shown apart; a run that did not record the outcome
  is "not evaluated" and is left out of N. **Why:** the conservative
  reading; a crash hidden from the count would make the bound too low
  (Q1).
- **Decision MC-7:** a case is reproduced from its `run<N>.json` (JSON,
  never the pickles, S-04), applied with Basilisk's
  `SimulationExecutor.applyModification`, and refused when the
  scenario's hash differs from the batch's. **Why:** it is the
  controller's own data and setter, so the case is the same; a changed
  scenario would give a different case under the same number (Q3).
- **Decision MC-8:** the batch seed (SRelD K-24) waits for phase B
  (B1). **Why:** today's draws are reproducible; a different seed is
  needed for a second, independent batch, which is less urgent than
  judging one batch (Q2).
- **Decision MC-9:** every new parameter and statistical method goes
  through `config/parameters.py` and `config/models.py`, with its
  source; a value without a source is "TBD". The brief's `settings.py`
  and `model_choices.py` are these two files. **Why:** CLAUDE.md and
  the transparency audit's registry (item 6).
- **Decision MC-10:** `monte-carlo` exits with 5 (ICD-02, "the check did
  not pass") when a requirement with an allowed probability is not shown
  met; 3 (a run failed) comes first. **Why:** a script can tell a batch
  that ran but does not meet its requirement from one that failed; 5
  already means this for `reproduce`, `fsw-status` and `sil` (Q5).

## Monte Carlo phase A, part 1: outcomes, crashed runs, requirements (2026-11-21)

Items A1, A4 and A2 of [`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md),
built as the plan says. The owner answered Q1, Q2, Q4, Q5 and Q8 for this
work. MC-11 to MC-15 were provisional; **the owner confirmed them on 2026-11-24.** They
confirm MC-6, MC-8, MC-5 and MC-10, and keep the "mean ± 3 sigma" lines.

- **Decision MC-11 (confirmed by the owner on 2026-11-24; Q1):** a
  crashed run counts as not meeting every requirement and is shown
  apart: it is in N and in k, and the Requirements table has the column
  "Of which crashed". **Why:** the owner's answer; it is MC-6, the
  conservative reading.
- **Decision MC-12 (confirmed by the owner on 2026-11-24; Q2):** the
  batch seed goes to phase B. Schema version 6 holds the requirements
  only. **Why:** the owner's answer; it is MC-8.
- **Decision MC-13 (confirmed by the owner on 2026-11-24; Q4):** the
  confidence is required per requirement, with no default in the code
  or in the editor. The limit has no default either. A new requirement
  in the editor starts with both "Not set"; the list and the draft
  scenario hold it as it is, and the scenario's check refuses it and
  names the field (the Problems panel shows it). For this, the editor
  checks only the batch's settings and dispersions as they are typed
  (`MonteCarloConfig.validate_settings`); `validate` checks the
  requirements too. **Why:** the owner's answer, and a number without a
  source is not allowed (MC-9). A form that refused every edit until the
  confidence was set would force one order of typing.
- **Decision MC-14 (confirmed by the owner on 2026-11-24; Q5):**
  `monte-carlo` exits with 5 when a requirement with an allowed
  probability is not shown met; 3 (a run failed) comes first. Checked
  before use: ICD-02 and `cli.py` give 5 (`EXIT_CHECK_FAILED`) to "the
  command ran and its check did not pass" (`fsw-status`,
  `sil --max-error`, `reproduce`), and no command gives 5 another
  meaning. So 5 is free for this use and fits the scheme. **Why:** the
  owner's answer; it is MC-10.
- **Decision MC-15 (confirmed by the owner on 2026-11-24; Q8):** the
  thermal and operations batches keep their "mean - 3 sigma" and "mean +
  3 sigma" lines for now. Percentiles are phase B (B3). **Why:** the
  owner's answer.
- **Decision MC-16:** how A1, A4 and A2 are built, where the plan leaves
  the choice open. Each choice has its reason:
  - The requirements' evaluation and the bound are a new module,
    `engine/monte_carlo_requirements.py` (Basilisk-free), mapped to
    SRS-F-13 in the SDD. **Why:** `monte_carlo_results.py` reads and
    saves the summary; the statistics of a requirement are a separate
    concern with their own tests.
  - The summary also keeps `probability_bound`, the bound's model, next
    to `requirements`. The plan lists only `requirements`. **Why:** as
    `spread_statistic`, an opened batch then reads with the model it was
    run with, also after a second model is added.
  - The binomial sum starts at its largest term (the mode, or k) and
    goes outward. **Why:** the plan says "bisection on the binomial
    sum"; summed from i = 0, the first term underflows for a large
    batch and a small p. From the largest term the sum has about
    sqrt(N) terms that matter and no term underflows unless the whole
    sum does.
  - The second reference check of the bound is an independent
    computation, not a table: the regularized incomplete beta function
    I_p(k + 1, N - k), the bound's other form, computed exactly in
    rational numbers at the bound, must equal C. **Why:** SciPy is not in
    the `dev` extra, and no table of the bound was read here: a tabulated
    value from memory would be an invented number.
  - A run that cannot read its outcomes (an error in a figure) keeps
    none and is logged; the run is not failed. A requirement then counts
    it "not evaluated". **Why:** the run itself succeeded; failing it
    would hide its orbit.
  - Basilisk's data writer writes one file per key of the custom data
    (`spacemissionstudio_outcomes.data`, `..._outcome_units.data`). They
    are batch files (`BATCH_FILE_PATTERNS`), so `--overwrite` replaces
    them. **Why:** found by `test_an_earlier_batch_is_replaced_only_with_overwrite`.
  - The Runs table (GUI and CSV) adds the outcome columns, the crashed
    runs, "Status" and "Meets all requirements" only when the batch has
    them, after the existing columns. `run_table`'s default is
    unchanged. **Why:** an older summary shows the table it showed
    before, the existing columns keep their places, and the golden files
    read the default. The CSV writes a missing value as `nan`, as before.
  - The crashed runs are `failed` of the summary: the runs the
    controller reports failed, and in a finished batch the runs whose
    file cannot be read. A cancelled batch has none (A4). **Why:** the
    same list the "Failed" tile counts.
  - The editor's Requirements list switches between the list and its
    empty state itself, not through `widgets.EmptyStack`. **Why:**
    `EmptyStack` follows the list model's `modelReset`, which a
    `QListWidget` emits while it is destroyed; when the Monte Carlo group
    was the first widget of a test process, that reached the half
    destroyed stack ("Slot 'EmptyStack::' not found"). The same happens
    on `develop` with a bare `EmptyStack` under a `FormGrid` as the
    first test of a process. `EmptyStack` itself is not changed here: the
    other lists use it, and the fix belongs to its own change.
    *Superseded in 2.14.1* (below): `EmptyStack` is fixed, and the list
    uses it again.
  - The main window connects the Requirements tab's empty-state action
    to a bound method, not a lambda. **Why:** a lambda that holds the
    window kept a closed window alive (`test_a_closed_window_is_freed`
    failed); the B11 rule.
  - No new keyboard shortcut or palette entry. **Why:** no new frequent
    action. The Requirements tab is a tab of the Monte Carlo view, and
    a requirement is edited where the dispersions are.

## Monte Carlo phase A, part 2: run one case again (2026-11-21)

Item A3 of [`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md),
built as the plan says. The owner answered Q3 for this work. MC-17 was
provisional; **the owner confirmed it on 2026-11-24.** It confirms MC-7.

- **Decision MC-17 (confirmed by the owner on 2026-11-24; Q3):** a case
  is not run again when the scenario changed since the batch. The check
  compares the SHA-256 of the scenario as it is now
  (`output_provenance.scenario_sha256`: its canonical JSON, the
  dispersions and the requirements included) with `scenario_sha256` in
  the batch's `archive.provenance.json`. The batch already records this
  hash (transparency audit, Phase 2g), so no new record is needed and no
  file format changes for it. The message names both hashes, says why
  (the same case number would be a different case) and says what to do:
  open the batch's own scenario, unchanged (its file is named when the
  batch recorded one), then run the case again. A folder without
  `archive.provenance.json`, or whose record has no hash, is refused
  too: the case cannot be checked. **Why:** the owner's answer; it is
  MC-7. A case of a changed scenario run "with a warning" would show
  numbers that no batch ever had.
- **Decision MC-18:** how A3 is built, where the plan leaves the choice
  open. Each choice has its reason:
  - The case is built by the batch's own creation function
    (`_create_sim`), each entry of `run<N>.json` is applied in the
    file's order with `SimulationExecutor.applyModification`, and it is
    flown by `_fly`, which the batch's execution function now calls too.
    It uses no `model_base_dir`, as the batch uses none. **Why:** the
    same code builds and flies the batch's case and the case run again.
    Measured on template 25 (2 runs, 0.05 days, 145 kept samples, one
    and two processes): the positions agree to 0.0 m and the outcomes
    are equal; the acceptance limit is 1e-6 m.
  - The engine has `prepare_case` (build, apply, start up) apart from
    `replay_case` (that, then the flight). **Why:** the GUI's run worker
    flies the case itself, in chunks (`run_live`, for its progress and
    Cancel) or through `MissionEngine` with its Cancel. Flown in chunks,
    the positions also agree to 0.0 m.
  - `replay_case` returns the `ResultSet` and the Mission Sequence's
    `CommandSummary` (or None), as `MissionEngine.run` does; the plan
    says "the `ResultSet`". `api.monte_carlo_case` returns the
    `ResultSet`, as `api.run` does. **Why:** `--case --out-dir` writes
    what `run --out-dir` writes, the command summary included.
  - NumPy's and Python's global generators are not seeded with the case
    number times 10, as Basilisk's worker does before each case
    (`Controller.py`, `SimulationExecutor.__call__`). **Why:** the app
    draws nothing from them during a run (it uses seeded generators of
    its own: optical navigation, thermal sweeps); every model's noise
    comes from its `RNGSeed`, which `run<N>.json` holds. Seeding them
    would change the state of the whole GUI process.
  - The run's provenance gets `monte_carlo_case`: the batch folder
    (absolute), the case, the batch's scenario hash and the case's RNG
    seeds from `run<N>.json`; `rng_seed_note` says the seeds are the
    case's. It is a new optional field of `RunProvenance`, written only
    when set. **Why:** the plan's record; every other run's record, and
    the golden files, stay as they are; a saved case run opens in an
    older version, which ignores the key (`run_store` keeps the fields
    it knows).
  - `monte-carlo --case N` exits with 1 when the case is refused (an
    input error, ICD-02), 3 when its run fails (a crashed case), and 2
    for `--out-dir` without `--case` or `--case` with `--overwrite`
    (usage errors). `--out-dir` defaults to `results`, as for `run`. The
    refusal is checked before `--out-dir` is made. **Why:** the exit
    codes keep their ICD-02 meanings; a refused case writes nothing.
  - Run This Case is a command of the window's registry
    (`run.monte_carlo_case`, category Run, area Results): the Run menu,
    the command palette, Ctrl+Shift+R, the button under the Runs table
    and the table's right-click menu. It acts on exactly one picked run;
    otherwise it is disabled and its tooltip and palette entry say why.
    **Why:** design rule 5 (keyboard first) and the plan ("shortcut in
    the tooltip"); Ctrl+Shift+R was free and sits next to Run (Ctrl+R).
  - The worker checks the hash and reads the case, not the GUI thread.
    A refusal is the worker's `refused` signal: a warning row in the
    Problems panel, which opens, until another case runs or another
    batch is shown; the Log, a toast and the status bar say it too, as
    for any run that cannot start. Success is the run's toast ("Monte
    Carlo case 7 ran again as Run 3"), and Run › History lists the run
    with the mode "Monte Carlo case 7". **Why:** design rule 6 (file I/O
    in workers) and CLAUDE.md (success a toast, a problem in Problems).
    The window checks the case first, on the GUI thread, with
    `engine.monte_carlo_case` (no Basilisk import; it reads two small
    JSON files and hashes the scenario). A refused case so starts no run
    and leaves the views of the run shown before as they are. The worker
    checks again as a backstop. The window's check cannot see the data
    files a case uses (MC-19): they are known only when the service is
    built, which needs Basilisk. A changed data file is therefore refused
    by the worker (its `refused` signal, the same Problems row), after
    the views of the run shown before were cleared. The user manual's
    Run This Case and the how-to note say so.
  - A case run has no live 3D View; Live plot works. **Why:** the live
    view attaches its probe while the service starts up, and the case is
    started as the batch started it.
  - The worker imports pandas on the GUI thread before the first case,
    as `MonteCarloWorker` does before a batch, for the same race with
    plotly (Windows CI). **Measured here: 280 ms, once per process**,
    the first time a case or a batch starts; the 50 ms target of design
    rule 6 is not met for that one click. **Why:** the race crashed CI;
    the cost is paid once, and not again when a batch ran first.
    *Superseded in 2.14.1* (below): the worker imports pandas, and the
    plots wait for that import.
- **Decision MC-19:** a case runs with the batch's reference data, in
  the batch and when it runs again. Found by the Linux CI of PR #307:
  `test_a_case_run_again_is_the_batchs_case[2]` failed, 4.22 m apart
  after 0.05 days (0 at the first sample, 1.3e-4 m at the second). The
  cause: with `thread_count > 1` Basilisk's Controller runs the cases in
  worker processes (`multiprocessing.Pool`; Python 3.14 starts them with
  `forkserver` on Linux). A worker imports the engine again, so its
  module-level data folders (`spaceweather.DEFAULT_CACHE_DIR`,
  `earth_orientation.DEFAULT_DIR` and the others, computed from the home
  folder at import) were its own, not those of the process that started
  the batch. `tests/conftest.py` sets these folders in the test process
  only. The CI runner had the Earth orientation files installed in its
  real home folder (`earth-orientation --fetch`), so the batch flew in
  ITRF93 and the case run again in the test process in IAU_EARTH.
  Reproduced here with the NAIF files installed in a home folder of its
  own: the same 4.22010968 m; without them, 0 m. A newer space-weather
  download in the worker's home folder has the same effect where the run
  is in its days. Two parts, each with its reason:
  - `run_monte_carlo` keeps the data folders of its own process
    (`monte_carlo.data_folders`: the space-weather cache, the Earth
    orientation, small-body and ITU-R P.676-13 folders, user and system,
    the list `tests/conftest.py` sets) and passes them, as plain text,
    in the creation function's `functools.partial`. `_create_sim` sets
    them first (`apply_data_folders`), in the worker before it builds.
    **Why:** every case must read what the process that starts the
    batch reads. In the app the values are already the same, so no
    result changes; the golden files are byte-identical. The GUI's
    batch child (`gui.monte_carlo_process`, spawned) computes them from
    the same home folder as the window, so it is not changed.
  - Each successful run keeps its data files (`SimulationService.
    _data_files`, as built, before the flight: kind, path and SHA-256)
    in its retained custom data (the same retention function as the
    outcomes, key `spacemissionstudio_data_files`) and in the summary as
    the optional key `data_files` (format 1 still, as MC-3). A case run
    again (`prepare_case`, once the service is built) compares its own
    with the batch's record of that case, by SHA-256 only (a folder that
    moved is the same data), and is refused (`MonteCarloCaseRefused`)
    when a file changed, is missing, or is used only now or only in the
    batch. The message names each file by its kind, both hashes, the
    usual cause ("a newer download" for the space weather) and what to
    do: use the batch's data files, or run the batch again. **Why:** a
    case flown with other data is not the batch's case; with the first
    part alone a download between the batch and the case would still
    give other numbers without a word.
  - Not checked for the data files: a summary without `data_files` (a
    batch made by 2.13.1 or earlier) and a case that crashed (it kept
    no data). **Why:** there is nothing to compare with; refusing every
    older batch would take away Run This Case for it.
  - The data-file refusal of `monte-carlo --case` comes after
    `--out-dir` is checked, with status 1 as for a changed scenario.
    **Why:** the files are known only when the case is built.

## 2.14.1: small fixes (2026-11-22)

Three items of `BACKLOG.md` "Next release". Each choice has its reason.

- **A batch's and a case's worker import pandas themselves, with
  `FIRST_IMPORTS` held** (`background_threads.import_pandas`). This
  replaces the import on the GUI thread of MC-18 and of the 2026-10-28
  fix. **Why:** design rule 6. The first start took 258 to 271 ms of the
  GUI thread; now it takes under 1 ms. `MonteCarloWorker` also imports
  `engine.monte_carlo` with the lock held, as `RunWorker` imports its
  engine (K-44: one heavy first import at a time).
- **The GUI thread's plots wait for an import of pandas in progress**
  (`background_threads.wait_for_pandas`, called where the GUI thread runs
  plotly: the Results figures and their JSON, Compare, the 3D model view).
  **Why:** plotly and narwhals read pandas from `sys.modules` and do not
  wait, so the lock alone does not cover the race: the GUI thread does
  not hold it, and it must not wait for it, since the space-weather
  warm-up holds it too. Python's import waits on the module's own lock,
  so the plot waits only for the rest of that import. **Trade-off:** a
  plot built during the import waits up to about 250 ms (measured
  233 ms); this happens only for a plot drawn in that time.
- **Signals that a child sends as it is deleted reach their owner
  through `widgets.connect_while_alive`**: `EmptyStack`'s model signals
  and every `currentChanged` of a tab or stacked widget connected to a
  method (SRelD K-44). It connects a plain function that holds the method
  weakly. **Why:** Python's collector frees a dropped widget tree one
  wrapper at a time, and shiboken then can delete a child before its
  parent; the child's signal reached an owner whose wrapper was already
  cleared ("Slot 'EmptyStack::' not found", "Slot 'MainWindow::' not
  found"). Python clears weak references before it clears the wrappers.
  A direct connection cannot be guarded: PySide fails before the method
  runs. A disconnect on `destroyed` would be one more direct connection
  of the same kind. A test keeps every such signal on the helper.
- **The scenario editor's tab slot gets the tabs as an argument**
  (`sender=` of the helper). **Why:** `QObject.sender()` is None in a
  call through a plain function.
- **The Monte Carlo editor's Requirements list uses `EmptyStack` again,
  with `fit_rows`**; MC-16's own switching is removed. **Why:** the cause
  is fixed in `EmptyStack`; `fit_rows` as the spacecraft and ground
  station lists (UI-05: a short list is as tall as its rows). Before, the
  list kept no height limit while it had rows.
- **CI runs each reference data download through
  `scripts/retry_download.py`**: four attempts in all, 60 s apart, any
  non-zero exit status tried again, the last status kept. **Why:** the
  ITU server's outage lasted a few minutes; three minutes of pauses
  cover that, and a real failure still fails the step. A retry option on
  the fetch commands would change the CLI (ICD-02) for a need of CI
  only; the script changes no interface and works in bash and
  PowerShell. A kept copy checked by SHA-256 (the backlog's other
  option) needs a cache or a stored file and its own update; the retry
  needs neither.
- **The release workflows' `kernels-status` is not wrapped.** **Why:** it
  checks the installed package with an empty cache and must download
  nothing; a failure there is a fault of the package.

## Monte Carlo phase B, part 1: batch seed, thermal node limits, small fixes (2026-11-23)

Items B1, B4 and B8 of [`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md),
built as the plan says. The owner answered Q2 for this work: the seed is
phase B and has its own schema step (MC-12). The work ran without
questions; each choice below has its reason.

- **Decision MC-20: the batch seed** (B1, SRelD K-24). `monte_carlo.seed`
  is optional, a whole number from 0 to 2147483647, empty by default.
  - Empty: nothing changes. The creation function draws nothing from
    NumPy's legacy global generator or Python's `random` and does not
    reseed them, so the Controller draws from the state its own seeding
    (the run index times 10) left: today's draws. **Why:** batches and
    golden files made before stay as they are; a test checks the state.
  - Set: the creation function, first, reseeds both generators from the
    batch seed and the run index (`engine.monte_carlo._reseed`). The
    order was checked in Basilisk 2.12.0's installed
    `Basilisk/utilities/MonteCarlo/Controller.py`
    (`SimulationExecutor.__call__`, read only): seed with index × 10,
    call the creation function, draw every model's `RNGSeed` from
    `random`, then every dispersion from NumPy. **Why:** the creation
    function is the only code of the app that runs between Basilisk's
    seeding and its draws, and it needs no change to Basilisk.
  - The run index is read back from NumPy's state: right after
    `numpy.random.seed(<int>)` the MT19937 state's first key is that
    integer and its position is 624 (nothing drawn yet). A state that is
    not so (another Basilisk order) fails the run with a message that
    names plan risk R1. **Why:** Basilisk does not pass the index to the
    creation function; a seeded run must not draw from a state it cannot
    name, and a test fails if a new Basilisk changes the order.
  - Both generators get the four 32-bit words of
    `numpy.random.SeedSequence(entropy=seed, spawn_key=(index,))`
    (NumPy's own way to derive independent streams for parallel work);
    `random` gets them as one integer. **Why:** each run's stream is its
    own; the same seed gives the same draws with one process or many (a
    test runs both), another seed other draws.
  - The range is that of the editor's whole-number field, as
    `sim_settings.seed`. **Why:** one range for the two seeds a user sets.
- **Decision MC-21: where the seed is recorded.**
  - The batch summary: optional key `seed`, written only when set
    (format 1 still, as MC-3). **Why:** an older version opens the
    batch; an older batch reads as "no seed".
  - `archive.provenance.json`: `monte_carlo_seed`, always (null for
    Basilisk's own seeding), and `rng_seeds` says the seeds were drawn
    after the batch seed reseeded the run. **Why:** a provenance record
    says what was used, also "none".
  - A case run again (A3): the run's `monte_carlo_case` gains
    `batch_seed`, only when the batch had one. The case itself is not
    reseeded (MC-18 stands): its draws and seeds come from its
    `run<N>.json`. A test runs every case of a seeded batch again: the
    positions agree to 1e-6 m, the outcomes are equal, and the global
    generators are untouched. **Why:** the case file already holds what
    the seed produced; reseeding would change the state of the GUI
    process.
  - The seed is part of the scenario, so of its hash: a case of a seeded
    batch is refused for the scenario with another seed (MC-17). **Why:**
    another seed is another batch.
  - `monte-carlo` prints "Batch seed: N" only when one is set; the
    Monte Carlo view says "Batch seed N." in its hint line. **Why:** the
    output of a batch without a seed stays as it was.
- **Decision MC-22: the thermal Monte Carlo's confidence** (B4).
  `thermal.monte_carlo.confidence` is optional, in (0, 1), with no
  default; without it, the node limits give counts and the estimate
  only. It is written only when set, so template 34 saves as before. It
  shares schema step 7 with the batch seed: both are phase B, part 1,
  and one step marks the files that 2.14.1 refuses. **Why:** a default
  would be a number without a source (MC-9, MC-13); one step per pull
  request, as phase A.
- **Decision MC-23: how a thermal batch is judged against its node
  limits** (B4).
  - Each node with an operating or survival range gets one row per range
    it has, in the thermal model's order, operating first. The ranges
    are the case's (its overrides applied).
  - A run leaves a range when its lowest temperature is below the low
    end or its highest above the high end; a run on a limit is inside.
    The extremes are those of the run's own solved temperatures, not of
    the ones the summary keeps on the first run's time grid. **Why:**
    the exact meaning of "leaves the range"; the kept series are
    resampled and could miss a peak.
  - A run whose draw the model refuses (a "failed" thermal run) counts as
    leaving every range, shown apart ("Of which failed"). **Why:** the
    same conservative reading as a crashed run and a requirement
    (MC-11).
  - The estimate is k/N; the bound is A2's
    (`engine.monte_carlo_requirements.clopper_pearson_upper`), by the
    model `monte_carlo.probability_bound` in effect for the scenario.
    **Why:** one statistic and one model for both, with its source.
  - The counts are made when the batch is solved and kept in the thermal
    summary as the optional key `node_limits` (one row per node and
    range), with `probability_bound`; an opened batch shows the rows it
    keeps. A thermal summary saved before has none, and the tab says so.
    The requirements' verdicts, in contrast, are computed when the batch
    is read (MC-16). **Why:** the exact extremes exist only while the
    batch is solved.
  - The thermal summary also keeps what each failed run drew
    (`failed_drawn`, as A4 does for orbit batches). **Why:** B8 puts the
    failed runs in the Runs table.
  - The GUI shows the rows in a new "Node limits" tab of Results › Monte
    Carlo, a `DataTable` (sortable, copyable), visible for a thermal
    batch only; the runs outside are in each count's tooltip.
    `spacemissionstudio thermal --monte-carlo` prints the same table.
    **Why:** CLAUDE.md design rule 4 (a long, sortable list is a
    `DataTable`); a tab, as the requirements have one.
- **Decision MC-24: the small fixes** (B8).
  - "Thread count" is "Processes" in the editor and in the Problems
    panel's field title. The file keeps `thread_count`. **Why:** the
    plan's item; a file change would need a migration for a label.
  - The "Failed" tile shows the count ("0" when none). The run numbers
    are in the tile's tooltip. The Runs table already lists the crashed
    runs whose draws the batch kept, with "crashed" in its Status
    column; a thermal batch's table now does the same with "failed". No
    new filter: the Status column sorts. A batch saved before A4 keeps
    no draws of its failed runs; the table cannot list them, and the
    tooltip says so. **Why:** the plan names "a filter or a status
    column already there"; the column exists, and a second way to find
    the same rows adds nothing.
  - The starting attitude (`attitude_sigma_bn`, Euler-angle bounds) is
    in degrees in the form, with a "°" suffix, and in radians in the
    file. A bound that was read and not edited is saved exactly as read.
    **Why:** degrees, as every other angle of the GUI; converting an
    unedited value to degrees and back can change its last digit, and
    opening a form must not change the file.
- **Decision MC-25: tests changed for this work.** Two non-GUI tests
  pinned version 6: `test_migrations.py`'s step 5 to 6 now checks the
  step itself (it already did) and that the file reaches the current
  version, as phase A did for the step 4 to 5; `test_scenario_schema.py`'s
  requirement round trip pins 7. Two GUI tests changed, logged in
  `docs/ui/TEST_CHANGES.md`: the "Failed" tile's expected text and the
  renamed field in the display-units test (plus the new "Batch seed"
  field, a seed without a unit). `test_template_claims.py`'s template 34
  test and `test_thermal_studies.py`'s command-line test gained checks.
  **Why:** CLAUDE.md: no test weakened; each change keeps the check's
  strength or adds to it.

## The Budgets area shows quickly (SRelD K-40, 2026-11-23)

The first item of `BACKLOG.md` "Next release".

- **An area's page (`shell.AreaPage`) tells Qt that its height does not
  follow its width** (`hasHeightForWidth` is False). **Why:** the
  Equipment page has a word-wrapped note, so the page said True, and
  Qt's stacked layout then asked every area's page, the hidden ones too,
  for its height for a width at each show. That was the whole cost: on
  Linux the Budgets area took 8 to 11 ms to show (438 widgets, only 52
  of them shown) and takes about 1 ms now; detach and attach take 3 to
  5 ms instead of 10 to 12 ms. A page fills the area stack and the main
  window ignores a height for width, so nothing that the window shows
  changes: 82 grabs of every area and tab at three window sizes and of
  the detached Budgets window were the same before and after, except for
  a toast or a page caught at another moment, which also differ between
  two runs of the same code.
- **The fix is at the area's page, not at the note.** **Why:** a note
  that does not wrap, or that has no height for width, would show
  differently in a narrow window. At the page, every area gains, and the
  wrapped labels inside a page still get their height from the page's
  own layout. A cut at `BudgetsViews` as well gave no more: the rest of
  a move is the window change itself.
- **The move test's limit is a plain 50 ms again**, as the backlog item
  asks; the rule "twice the show time plus 10 ms" is gone
  (`docs/ui/TEST_CHANGES.md`).

## Pointing error budget: design (2026-11-23)

The second item of `BACKLOG.md` "Next release": the design and its
decisions first, then the owner's choice of scope
(`docs/developer/pointing-error-budget-design.md`). All decisions are
provisional until the owner answers that page's section 7. No code
changed.

- **PE-1. A "Pointing" tab of the Budgets area.** **Why:** the area holds
  the spacecraft's other budgets, and its tables, report and CLI can be
  reused.
- **PE-2. The data is a `pointing` subsection of a spacecraft's
  `budgets`, every value a `SourcedValue`.** **Why:** as the other
  budgets; a value without a source is "TBD", never a default number.
- **PE-3. Clean room from ECSS-E-ST-60-10C's public concepts only.**
  **Why:** the owner's rule; no other tool's name, user interface, files
  or numbers, and no text or table of the standard reproduced.
- **PE-4. Summation per index and axis: means linearly, independent
  standard deviations root-sum-square, correlated groups linearly.**
  **Why:** the standard summation idea, and simple to check by hand.
- **PE-5. No default probability level; a new requirement has "TBD".**
  **Why:** every number has a source (question 2 to the owner).
- **PE-6. Per-axis first; a line-of-sight value from two axes by a
  stated rule.** **Why:** per-axis is the simplest correct form
  (question 3 to the owner).
- **PE-7. A periodic contributor enters an index by the share of its
  amplitude seen in the window.** **Why:** the full amplitude in every
  index overstates relative errors over short windows (question 4 to the
  owner gives the simpler, conservative choice).
- **PE-8. A budget with a "TBD" input shows "TBD" for the indices it
  enters.** **Why:** a smaller number would claim more than is known.
- **PE-9. The recommended scope is option B** (the table, plus the
  scenario's sensor noises as knowledge contributors). **Why:** most of
  the value for a third of option C's effort; C is its own item.
- **The owner's answers (2026-11-24): "as per your recommendation"** to
  the design's section 7. PE-1 to PE-9 are final: scope B first, then C
  as its own item; no default probability level (PE-5); per axis and a
  line-of-sight value in the first step (PE-6); the window share rule
  for periodic contributors (PE-7); a tab of the Budgets area (PE-1).

## A hidden area that becomes wider lays the window out again (2.14.2, 2026-11-23)

CI on `develop` (`ce6123e`, run 45114509231) failed
`test_the_sweep_table_fits_the_page_at_1280[inspector]`.

- **An area's page passes its layout request to the area stack while it
  is hidden** (`AreaPage.event`). **Why:** `QStackedLayout` makes the
  stack as wide as its widest page, hidden pages too, but Qt ignores
  `updateGeometry()` from a hidden widget. When the hidden Timeline page
  became wider (its filters, with the theme's fonts: 923 to 1039 px),
  the window kept its old layout: the stack 923 px wide with a minimum
  of 1039 px, the Inspector 277 px, the sweep table 889 px for 947 px of
  headings. It changed only when some other change laid the window out
  again, so the test passed or failed by timing. Measured: the module
  with the theme applied failed 2 of 4 times on `7a9a25f` (before K-40)
  and 6 of 12 times on `develop`; with the fix 11 of 11 passed.
- **K-40 is not the cause and stays.** **Why:** the same failure, with
  the same widths, came on `7a9a25f`. The fix does not ask a hidden page
  its height for a width, so the Budgets area still shows in about 1 ms
  and K-40's probe test passes.
- **Only the request is passed; the hidden page is not laid out.**
  **Why:** laying it out (`QLayout.activate()`) would arm it for its next
  change too, but it asks its wrapped labels their height (K-40's probe
  was asked once). Qt sends a hidden page's request only while its
  layout is armed (laid out since its last change); a later change then
  waits for the next layout of the window, as before.
- **The Windows failure of `test_every_customize_button_is_inside_the_list`
  (PR #313, job 137490865645) is not changed.** **Why:** its numbers
  (the details 320 px wide, its buttons 169 and 266 px wide, 20 px high)
  show a button row wider than the details column, on the shown Home
  page. That is not the hidden-page fault and not K-40, which only
  changes what the stack asks its pages. It did not come in 25 local
  runs, with or without the theme, so no fix is guessed.

## The Home details' buttons wrap (2026-11-23)

`test_every_customize_button_is_inside_the_list` failed on the Windows
runner on `feature/monte-carlo-seed` (#313), twice with the same numbers:
the details column 320 px wide, its two buttons 169 and 266 px wide and
20 px high.

- **The cause.** The details column put Open template and Customize and
  open... in a `QHBoxLayout`. The details' scroll area has no horizontal
  scroll bar, so the part of the row past the column's edge was hidden.
  With a larger font the row squeezed the buttons and cut their text
  (Linux) or went past the edge (the Windows runner).
- **Why only on #313.** A GUI test runs in the native style and font
  unless the test or an earlier test in the same process applied the
  theme (see `test_stale_results_and_window_size.py`'s `app_theme`). The
  buttons were 20 px high, so the theme (32 px controls) was not
  applied. On `develop` an earlier test on that worker had left it
  applied; #313 adds tests, so pytest-xdist gives the Windows worker
  other tests in another order. No test leaks a font or a style sheet:
  every `setFont` and `setStyleSheet` in the tests is restored.
- **Decision: a `FlowLayout`** (`gui/flow_layout.py`, already used for
  the Results toolbar and the overview cards) instead of the row. The
  buttons keep their own width and sit side by side while they fit;
  otherwise Customize and open... goes below Open template. **Why:** it
  fixes the layout for every font and column width, not only for the
  runner, and it needs no new code.
- **Test:** `test_the_details_buttons_go_one_above_the_other_when_they_do_not_fit`
  gives both buttons the largest font with which each fits the column
  alone but the two do not fit side by side (chosen from the measured
  widths, so it holds in the theme and in the native style). It failed
  before the fix (the buttons stayed side by side and were squeezed) and
  passes after. A first version used a fixed 26 px font: on the Windows
  runner's native style one button alone was then wider than the column.
  No existing test changed.

## Monte Carlo phase B, part 2: outcome statistics, sensitivity, trust checks (2026-11-23)

Items B2, B3 and B6 of [`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md),
built as the plan says, on part 1 (MC-20 to MC-25). The owner has not
answered Q8 (which percentiles; the "mean ± 3 sigma" lines). The work
ran without questions. **MC-27 is provisional: the owner may change
it.** Each choice below has its reason. No scenario field changed, so
there is no schema step: model choices and parameters live in the
project configuration, not in the scenario file. The golden files are
byte-identical.

- **Decision MC-26: the sensitivity** (B2).
  - The model choice `monte_carlo.sensitivity_measure` has two models:
    `spearman` (the default; C. Spearman, American Journal of
    Psychology 15(1), 1904, pp. 72-101) and `pearson` (K. Pearson,
    Philosophical Transactions of the Royal Society of London A 187,
    1896, pp. 253-318). **Why:** the plan's two; the rank correlation
    finds any monotonic relation and a few extreme runs move it little.
  - NumPy only (`engine/monte_carlo_statistics.py`, Basilisk-free and
    Qt-free). Ties get the mean of the ranks they share; Spearman's is
    Pearson's correlation of those ranks. **Why:** that is Spearman's
    coefficient with ties; no SciPy in the dependencies.
  - Pairwise: a run counts for a pair when it recorded both values. A
    crashed run has no outcome, so it is out of every pair; a run
    without one outcome is out of that outcome's pairs only. N is shown
    per pair. **Why:** the task's rule; leaving a run out of every pair
    for one missing outcome would hide data.
  - No value ("—", None in the engine, never NaN) for a column that
    does not vary over the pair's runs, and for a pair of fewer than 3
    runs. **Why:** a constant column has no correlation; two points
    always lie on a line, so 2 runs would always give ±1.
  - The inputs are the drawn values the summary keeps; the outcomes are,
    per spacecraft, the final radial, along-track and cross-track
    offsets (the Runs table's, in km) and the Overview figures; a
    thermal batch's each node's lowest and highest temperature; an
    operations batch's drawn "outcome: ..." values and each profile's
    lowest and highest value. **Why:** the values a batch already keeps
    per run; the final offsets are the classic result of templates 09
    and 25, which have few Overview figures.
  - The final offsets are rounded to the millimetre (1e-6 km) for the
    statistics and the correlations. **Why:** below a millimetre an
    offset is rounding noise (runs that do not differ at all), as the
    tiles already read it (`format_km`); a correlation of noise would be
    a false lead. The Runs table and its CSV keep the full values.
  - The table is sorted by the size of the correlation, whatever its
    sign (the column's sort key is the absolute value), the pairs
    without a value last. One signed column, no second "size" column.
    **Why:** the plan's "sorted by its size"; a click sorts again.
- **Decision MC-27 (confirmed by the owner on 2026-11-24; Q8): the
  percentiles shown and the band of the thermal and operations
  batches.**
  - The percentiles shown are the parameter `monte_carlo.percentiles`
    ([%], a list), default 1, 5, 50, 95 and 99 %. Its source is "TBD:
    the owner has not named them" (since 2026-11-24: the owner's confirmed
    answer). **Why:** the plan makes it a project
    parameter with the owner's value; until then the median, the 5th
    and 95th and, as the tails, the 1st and 99th.
  - The "mean - 3 sigma" and "mean + 3 sigma" lines stay (MC-15 left
    them to this phase). Their legend labels are now "mean - 3 standard
    deviations (not a probability bound)" and "mean + 3 standard
    deviations (not a probability bound)", and the line under the view's
    title says the same of the band. The values are not changed.
    **Why:** the plan's first option of Q8; the band is useful for the
    eye, and the label stops it being read as a 99.7 % interval, which
    it is only for a normal distribution. The percentiles are in the
    Statistics tab, so no percentile lines are added to the band plot.
- **Decision MC-28: the outcome statistics** (B3).
  - The model choice `monte_carlo.percentile_method` has one model,
    `linear`: `numpy.percentile` with `method="linear"`, NumPy's
    default, Hyndman and Fan's definition 7 (The American Statistician
    50(4), 1996, pp. 361-365). **Why:** the plan's first model; a
    percentile computed with NumPy from the Runs table's CSV is the same
    number. The choice exists so that another model can be added, as
    `monte_carlo.probability_bound`.
  - Per outcome: N (the runs that recorded it), the minimum, the
    percentiles, the maximum, in a `DataTable` with a "Unit" column
    (outcomes of several units share the table). The empirical
    distribution F(x) is drawn as a step plot from 0 to exactly 1.
    **Why:** design rule 4 (every number with its unit); a step plot is
    the distribution itself, with no method to choose.
  - The batch keeps the three choices it was run with in its summary
    (`sensitivity_measure`, `percentile_method`, `percentiles`; optional
    keys, written by every new batch, format 1 still, as MC-3), and the
    provenance records both models under `models` (they apply to
    `monte_carlo`). A summary written before reads with the defaults; an
    unknown model or a percentile outside 0 to 100 is refused. **Why:**
    as `spread_statistic`: an opened batch reads the same later,
    whatever the project file says by then.
  - The CLI does not print the new tables in this part. **Why:** the
    plan's B5 (the batch report) and B7 (the CLI) are the items that
    add them; `monte-carlo`'s output and the golden files stay as they
    are.
- **Decision MC-29: the trust checks** (B6).
  - A plausibility check (`engine.scenario_checks.plausibility_warnings`,
    so the Problems panel lists it while typing), rule
    `monte_carlo.nominal_outside`: while Monte Carlo is on, a dispersion
    of `dry_mass_kg`, `drag_coeff` or `srp_coeff` whose bounds do not
    contain the spacecraft's value (a value on a bound is inside), or
    whose mean (a normal one) differs from it by more than 1e-9 of it.
    The message starts with the spacecraft and the field, so a
    double-click opens the field. **Why:** these three draw an absolute
    value and have a nominal value in the spacecraft. The orbit
    elements, the inertia and the body rate are spread around the
    spacecraft's own value, so they always follow it. The starting
    attitude draws three 3-2-3 Euler angles in one interval; an
    attitude has more than one such angle set, so a containment check
    would give false findings. 1e-9: only floating-point noise is
    allowed; a deliberate offset is the finding's case, and a warning
    never stops a run.
  - Only while Monte Carlo is on. **Why:** the same as
    `monte_carlo.processes`; a scenario that does not run a batch does
    not need its dispersions checked.
  - No template gives the finding, with Monte Carlo on as saved and
    turned on (a test checks the 36). Template 25's drag coefficient 3.0
    is on its dispersion's upper bound, so inside.
  - A batch opened (or finished) while the open scenario's SHA-256 is
    not the one in its `archive.provenance.json` shows a warning under
    the view's title, a `NoteList`, with both hashes and the batch's
    scenario file when it is recorded. It reuses
    `monte_carlo_case.batch_scenario_hash` and the hash Run This Case
    compares (MC-17). Nothing is said with no scenario open, with a
    scenario that does not validate, or for a folder that does not
    record a hash (thermal and operations batches, older batches).
    **Why:** design rule 4 (a warning is a `NoteList` row); the same
    check as Run This Case, so the two never disagree. It is not a
    Problems row: the batch is not a problem of the scenario, and the
    note goes with the batch shown.
- **Decision MC-30: how the two tabs are built** (design rules 4 and 6).
  - Two new tabs of Results › Monte Carlo, "Statistics" and
    "Sensitivity", after "Runs": each a hint, a `DataTable` (sortable,
    copyable; Statistics keeps the batch's order until a header is
    clicked) and, under a splitter, its plot.
  - The statistics and the correlations are worked out in a worker
    (`gui.monte_carlo_insight.InsightComputer`, a `QThreadPool` of one
    thread, as the ground map's renderer), the first time one of the two
    tabs is shown for a batch. A newer batch replaces a request that
    waits; a result for a batch no longer shown is dropped; the pool
    waits for its job when it is deleted, and the window waits for it
    when it closes. **Why:** design rule 6. Measured here for 100 000
    runs: 4 drawn values and 6 outcomes (one with a run missing) take
    about 0.2 s, 10 drawn values and 30 outcomes about 0.5 s; too long
    for the GUI thread. A column that every run has is ranked and
    centred once, so a pair is one dot product (3.3 s before that, for
    10 and 30).
  - The plots are made on the GUI thread, but as Plotly's JSON form
    directly (the layout through plotly's `Layout`, the arrays as
    Plotly's typed arrays, base64), not as `go.Figure`. Measured here
    for 100 000 runs: the scatter's figure and page in about 12 ms
    (57 ms with `go.Figure`), the distribution's in about 10 ms (99 ms).
    A test makes both for 100 000 runs and requires under 50 ms (the
    best of three). Above 5000 points a plot draws with WebGL
    (`scattergl`). **Why:** design rule 6 without a second worker per
    picked row.
  - Each plot's web view is made the first time it has a figure
    (`InsightPlot`), with the theme's Plotly template (fonts, colours,
    the first series colour), axis titles with their units, and is built
    again on a theme change. **Why:** CLAUDE.md (plots lazily created,
    the template from the tokens, redrawn on `theme.on_change`).
  - The tab switch reaches the widget through
    `widgets.connect_while_alive` (2.14.1's rule for `currentChanged`).
- **Decision MC-31: tests changed for this work.** Two non-GUI tests
  list every model choice or parameter and gained the new ones:
  `test_model_registry.py`'s `_PAGES` (the two choices, on
  `monte-carlo-statistics.md`) and `test_config.py`'s `_MODEL_CASES`
  (the three parameters, each set by
  `test_monte_carlo_statistics.py::test_a_batch_reads_with_the_choices_it_was_run_with`).
  No GUI test reaches a widget another way, so `docs/ui/TEST_CHANGES.md`
  has no entry. **Why:** CLAUDE.md: no test weakened; each list only
  grows.

## Monte Carlo plot pages written off the GUI thread (2026-11-23)

`test_the_plots_of_a_batch_of_100000_runs_are_made_within_50_ms` failed
on the Windows runner for #314 (`e6902e4`): 102.6, 88.8 and 50.7 ms,
where the best of three must be under 50 ms. Here the same steps took
12 to 17 ms: the figure 4 to 5 ms, its JSON (base64 arrays) 5 to 10 ms,
the page 1 to 2 ms, plus the write of a 2 to 3 MB file that the test did
not count.

- **Decision:** `InsightPlot` builds the figure on the GUI thread and
  makes its JSON, its page and the page's file in one serial worker
  (`monte_carlo_insight.write_page`, a `QThreadPool` of one thread, as
  `InsightComputer`). The GUI thread then only loads the page. **Why:**
  the JSON and the file are most of the time and touch no Qt or plotly
  object. The figure stays on the GUI thread, because plotly checks its
  layout there for every other plot and is not made for two threads at
  once.
- Each page has its own file name (`monte_carlo_insight_<n>.html`). Only
  the newest page asked for is loaded; an older one is deleted when it
  arrives, and the page shown before is deleted when a new one is shown
  (a file the web view still holds stays until the folder is removed).
  An error writing a page is logged and leaves the shown page as it is.
- Measured here after the change: `show_figure` takes 4 to 7 ms of the
  GUI thread for 100 000 runs (12 to 17 ms before).
- **Test:** the timing test now times `InsightPlot.show_figure`, the GUI
  thread's part, best of three under 50 ms as before, and checks that
  the worker writes the page (over 1 MB), that it is shown and that the
  older pages are gone (`docs/ui/TEST_CHANGES.md`).
- **Amended 2026-11-24: the workers report through a relay.** The plot's
  worker emitted a signal of the plot. The Windows runner raised
  "TypeError: only accepts 0 argument(s), 3 given" when it did so while
  the plot was deleted (CI of #322). **Decision:** `InsightPlot`,
  `InsightComputer` and `ReportWriter` each own a `_Relay` (a parentless
  `QObject` with one `done` signal). The worker's task gets the relay,
  never the view, and emits the relay's signal. The view connects a
  method of its own. **Why:** a worker then never touches a view that
  may be in its destructor, and Qt ends the connection, and drops a
  queued result, when the view is deleted. Catching more exception types
  at the emit was rejected: it would hide the call into a half-deleted
  object, not prevent it. Details in `HISTORY.md`.

## Monte Carlo phase B, part 3: batch report, command line, template 37 (2026-11-23)

Items B5, B7 and B9 of [`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md),
built on part 2 (MC-26 to MC-31). The owner has not answered Q7 (a
template for the new features). The work ran without questions. **MC-34
is provisional: the owner may change it.** No scenario field changed, so
there is no schema step: the scenario stays at version 7, and the
command-line overrides are not scenario keys. The golden files of the 36
existing templates are byte-identical; template 37 has its own.

- **Decision MC-32: the batch report** (B5).
  - A new module, `engine/monte_carlo_report.py` (Basilisk-free,
    Qt-free), builds the report as a dict and writes it as JSON (`kind:
    "monte_carlo_report"`, `format` 1, `spacemissionstudio_version`,
    `created_utc` with `Z`) or as Markdown. The file's suffix chooses:
    `.json` or `.md`, in any case; another suffix is refused before
    anything runs or is written. **Why:** one file, two readers (a
    script, a person), and no format flag to forget.
  - Its sections: the batch (scenario name, kind, folder, epoch, run
    length, spacecraft or nodes), the settings (runs asked for, done and
    failed; processes asked for and used; the seed; the command-line
    overrides), the dispersions, the spread at the end (the view's
    tiles), the requirements (every field of `RequirementResult`, the
    verdict null without an allowed probability) with the bound's model,
    a thermal batch's node limits, the outcome statistics with the
    percentile method's model record, the sensitivity with the measure's
    model record and every pair, the crashed runs with what they drew,
    and the provenance (the batch's `archive.provenance.json`: scenario
    SHA-256, scenario file and its SHA-256, versions, models, seeds note;
    the data files with their SHA-256). **Why:** the plan's list, plus
    the spread, which is the view's headline.
  - The numbers come from the functions the view uses:
    `monte_carlo_requirements.evaluate`, `monte_carlo_statistics.insight`,
    `monte_carlo_results.final_spread` and `node_spread`. The GUI hands
    the report its own `Insight` when the Statistics or Sensitivity tab
    has worked it out, so the report holds the very objects the tables
    show. The Markdown cells come from the same text functions:
    `table_rows`, `node_limit_rows`, and `number_text` and
    `percentile_title`, which moved from `gui.monte_carlo_insight` to
    `engine.monte_carlo_statistics` (the GUI module keeps the names).
    **Why:** the plan's acceptance ("the report's numbers equal the
    view's") holds by construction, and a test checks it cell by cell.
  - JSON numbers are written in full (Python's shortest round-trip
    form); NaN and infinity are null (`allow_nan=False`). **Why:** a
    script reads the exact value the view rounds; strict JSON.
  - The data files are listed once per kind and SHA-256 with the number
    of runs that read each, from the summary's `data_files`; a summary
    without them falls back to the nominal run's record in the
    provenance, and says so. **Why:** a batch normally reads one set of
    files; a list per run would repeat it N times.
  - A batch made before this version has no `monte_carlo_settings`. Its
    report gives the runs and the seed from the summary, and says that
    the processes and the dispersions are not recorded. A thermal or
    operations batch says why it lists no dispersions. **Why:** the report
    never invents what the batch did not keep.
  - GUI: **Export report...** beside **Open results...**, enabled with a
    batch; a save dialog offers Markdown and JSON, and a name without a
    suffix takes the chosen format. The report is built and written by
    `gui.monte_carlo_insight.ReportWriter`, a one-thread `QThreadPool` as
    the insight's; success is a toast and Reports › Exports lists it
    (`monte_carlo_report`); a failure is said in a toast and the Log.
    The window's close waits for it with the insight. **Why:** design
    rule 6: for a large batch the statistics alone take 0.2 to 0.5 s; the
    GUI thread only starts the job (a test requires under 50 ms).
  - The Runs table's CSV writer moved to the engine
    (`monte_carlo_report.write_runs_csv`); the view's **Export table
    CSV...** calls it and writes what it wrote before. **Why:** the
    command line writes the same file; one writer.
- **Decision MC-33: the command line** (B7).
  - `monte-carlo --summarize DIR` runs nothing and reads only the
    summary. It takes no scenario (a usage error, 2, if one is given):
    the batch records what it ran with. It prints what a batch prints,
    writes the Runs table and, with `--report FILE`, the report. Nothing
    in DIR changes (a test compares every file's bytes). It exits 1 for
    a folder without a summary that can be read, 3 when a file cannot be
    written, 5 when a requirement with an allowed probability is not
    shown met, else 0; never 3 for the batch's own crashed runs, since
    no run fails in this command. **Why:** ICD-02's meanings; the same
    check as after the batch, so a script can judge an old batch.
  - Its Runs table goes to `--csv FILE`, by default `monte_carlo_runs.csv`
    in the working folder (the GUI's default name), with
    `<file>.provenance.json` beside it. Not in DIR. **Why:** a file
    added to the batch folder would make the folder "other" and
    `--overwrite` would then refuse to reuse it.
  - The CSV holds the first spacecraft's (or node's, or profile's) Runs
    table, as the view's first choice; with several, the command says
    which and that the window exports the others. **Why:** the table is
    per spacecraft by design (its offsets and outcomes); a merged table
    would be a second format. A `--spacecraft` flag can come later if
    needed.
  - `--csv FILE` and `--report FILE` also work after a batch run.
    **Why:** the plan's "monte-carlo --report FILE"; the CSV was the
    other half of G9 ("no CSV from the CLI").
  - The batch run and `--summarize` print the same lines (one function):
    as before, then the outcome statistics (the Statistics tab's
    columns) and the 10 strongest correlations, with a pointer to the
    report for the rest. **Why:** MC-28 left these tables to B5 and B7;
    every pair of a large batch (inputs times outcomes, 50 for template
    37) is too long for a terminal.
  - `--runs N` (1 to 100 000) and `--processes N` (1 to 256), the
    scenario file's limits, checked by argparse. They change a copy of
    the Monte Carlo settings for this batch; the scenario object and its
    file are not changed (a test compares the file's bytes), so the
    batch's scenario hash is the file's and Run This Case still accepts
    the file. **Why:** neither changes what a case draws (a case's draws
    depend on its index and the seed, MC-20), so the cases stay
    reproducible from the unchanged file.
  - Every new batch's `archive.provenance.json` gets
    `monte_carlo_settings`: `num_runs` and `thread_count` as used,
    `processes_used` (one per CPU at most), `seed`, the `dispersions` as
    the scenario file writes them, and `overrides`, each overridden value
    as `{"scenario": ..., "batch": ...}` (empty without one). Written
    always, also by the GUI's batches. **Why:** the plan's "recorded in
    the provenance"; a provenance record says what was used, also "no
    override" (as `monte_carlo_seed`, MC-21); the report reads the
    settings and dispersions from it, so `--summarize` needs no
    scenario.
  - `--case` with `--runs`, `--processes`, `--report` or `--csv`, and
    `--summarize` with `--case`, `--out-dir`, `--runs`, `--processes`,
    `--overwrite` or `--allow-scripts` are usage errors (2), said before
    anything is read. **Why:** each would be silently ignored otherwise.
- **Decision MC-34 (confirmed by the owner on 2026-11-24; Q7): template
  37.** A new template, "37 - Monte Carlo: requirements, statistics and
  sensitivity"; template 25 is unchanged, so no golden file changes.
  - Template 25's 150 kg satellite at 400 km (its gravity, Sun, Moon,
    real space weather, Cd 3.0), for 0.5 day; 30 runs, one process,
    batch seed 37; three dispersions: the orbit (1-sigma 0.5 km in
    semi-major axis, 0.02 deg in inclination, 0.05 deg along track), the
    drag coefficient (uniform 2.2 to 3.0, as 25) and the dry mass (normal,
    150 kg, 7.5 kg, 5 %); two requirements at 90 % confidence:
    R-ALT-01, lowest altitude at least 389 km with an allowed probability
    of 0.1, and R-DECAY-01, mean semi-major axis change at least
    -0.019 km with none. **Why:** each phase A and B feature shows: a
    verdict (met), an estimate with its bound and no verdict, the seed,
    percentiles of ten outcomes, and a sensitivity with a strong (Cd)
    and a weak (mass) driver. The limits are round numbers placed by the
    measured batch: 389 km is 1.4 km under the lowest run, -19 m cuts
    the tail.
  - 30 runs: the smallest batch whose bound at k = 0 (1 - 0.1^(1/30) =
    0.074) is under the allowed 0.1, and whose correlations stand out of
    their chance spread (about 1/sqrt(29) = 0.19). **Measured here: 53 s
    for the 30 runs in one process** (the CLI, wall time; 4 CPUs), about
    1.7 s a run. One process, as every other template: a template must
    not warn on a one-CPU computer (more processes than CPUs).
  - Measured with the seed: R-ALT-01 met (0 of 30, bound 0.0739);
    R-DECAY-01 2 of 30 (estimate 0.0667, bound 0.168); Spearman's
    correlation of Cd with the decay -0.90, of the dry mass +0.27.
    `tests/test_template_claims.py` checks these (slow: about a minute).
  - Its golden file was recorded with `scripts/update_golden_outputs.py
    37_ --write` and covers the usual run and a 2-run, 0.05-day batch;
    `tests/data/scenario_hashes.json` gained its two hashes. It has a
    Customize wizard (runs, seed, Cd bounds, dry-mass spread, the two
    limits, duration), a row in the templates' README and the learning
    path's "Uncertainty" step.
  - The wizard's page of the other settings headed a dispersion's group
    with its file name ("Dispersion: sat-1 dry_mass_kg"); it now says
    "Dispersion: sat-1 dry mass" (`gui.wizard_settings`). Found by
    `tests/gui/test_label_text.py` on template 37, whose orbit and mass
    dispersions are not all on its curated pages. **Why:** UI audit B4
    (labels, not identifiers); templates 09 and 25 never showed it.
- **Decision MC-35: tests changed for this work.** Lists that enumerate
  the templates grew by template 37: `tests/gui/test_home.py` (37 cards;
  the "monte carlo" filter finds 09, 25, 34 and 37, "4 of 37") and
  `tests/test_monte_carlo_statistics.py`'s check that no template has a
  false finding (37 files). `tests/gui/test_reports_and_settings.py`'s
  list of exports grew by "Monte Carlo report" (23). No GUI test reaches
  a widget another way, so `docs/ui/TEST_CHANGES.md` has no entry.
  **Why:** CLAUDE.md: no test weakened; each list only grows, and every
  check on the 36 templates still runs on them.

## Template 37's drawn orbit angles held to the golden angle floor (2026-11-23)

`test_37_the_batch_meets_its_altitude_requirement_and_the_drag_coefficient_drives_the_decay`
failed on the Linux CI runner (#316, `c6ef559`). One drawn value of the
first two runs differed from the golden file: the true anomaly,
-0.068391551 deg against -0.068390697 deg, which is 8.54e-7 deg, or
1.49e-8 rad = 2^-26 rad. The test compared every drawn value to 1e-12.

- **Cause:** the drawn orbit elements are not the generator's numbers.
  They come from `rv2elem` of the dispersed initial state
  (`monte_carlo._drawn_values`). Template 37's orbit is near circular, so
  its true anomaly comes through an arccos near 1, which gives 0 on one
  computer and 2^-26 rad on another. `tests/golden_capture.py` already
  describes this and holds such angles to `ABSOLUTE_FLOORS["deg"]`
  (1e-6 rad).
- **Decision:** the test compares a drawn value in degrees with that same
  floor, and every other drawn value (drag coefficient, dry mass,
  semi-major axis) still to a relative 1e-12. **Why:** the golden test of
  the same batch already uses this floor. The draws that the generator
  makes still have to match to the last digits.

## A cancelled Monte Carlo batch leaves no process (2026-11-23)

The backlog item of 2.15.0: twice, a local `pytest tests -n 4` did not end
within 60 min, with a `spawn_main` process and a
`multiprocessing.resource_tracker` alive at 0 % CPU.

- **Cause:** `gui.monte_carlo_process._stop_on` (Cancel, in the batch's
  child) takes one list of the child's processes
  (`multiprocessing.active_children()`), ends them, waits for them and
  calls `os._exit`. With 2 processes, Basilisk's controller runs the
  cases in a `multiprocessing.Pool`. The pool's worker-handler thread
  replaces a worker that ends. So it started a new worker after the list
  was taken, and that worker outlived the child. In the batch's child the
  start method is "spawn" (the child's own), so the orphan is a
  `spawn_main` process. It waits for ever on the pool's task queue
  (`SimpleQueue.get`, `SemLock.__enter__`): its parent is gone and it
  holds the queue's pipe itself. It holds the resource tracker's pipe
  too, so the tracker of the pytest worker does not end either. When the
  tracker or the orphan has the run's own stderr, a run piped to a
  filter never ends, although pytest has ended.
- **Evidence:**
  - Traced (a scratch `sitecustomize` that logs each process start): the
    cancel thread listed the data writer, the manager and pool workers 3
    and 4; 15 ms later the thread `_handle_workers` started
    `SpawnPoolWorker-1:5`; 16 ms after that the child called
    `os._exit(3)`. Worker 5 was the process left.
  - `py-spy dump` of every process left: the worker in
    `pool.worker` > `SimpleQueue.get` > `SemLock.__enter__`, parent PID 1;
    the tracker in `resource_tracker.main`, reading its pipe.
  - Before the fix, on `5ebbd3b`: 3 of 7 runs of `pytest tests/gui -n 4`
    (about 3.7 min each) left a worker and a tracker. The cancel test
    `test_a_monte_carlo_batch_can_be_cancelled_keeping_the_runs_finished`
    alone left them in 4 of 8 runs while the GUI suite ran beside it, and
    in none of 12 runs on an idle machine. Run with `-s` and piped to
    `tail -1`, 2 of 10 runs did not end in 150 s after pytest had ended;
    they ended when the two processes were killed.
  - No other test left a process in these runs.
- **Decision:** the batch's child puts itself in a group of its own
  before it starts a process (`_own_process_group`): on POSIX a process
  group (`os.setpgid(0, 0)`), and `run_batch` sends SIGKILL to that group
  when the child has ended after Cancel or without a result
  (`_end_process_group`); on Windows a job object with
  `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` that holds the child, so every
  process in it ends when the child ends. **Why:** a group takes the
  processes that start after any list is taken, and also those of a
  child that crashed. The alternatives do not end the race: a loop that
  takes the list again never ends, because the pool replaces every
  worker that ends; the controller's pool is Basilisk's and not
  reachable (no patching of Basilisk).
- **Trade-off:** on POSIX the batch's child is no longer in the group of
  the terminal that started the app, so Ctrl+C in that terminal does not
  reach it directly. Closing the window still cancels the batch. When the
  system refuses the group, the child logs a warning and the batch runs
  as before.
- **Test:** `tests/gui/test_run_worker.py::test_a_cancelled_batch_leaves_no_process_that_its_pool_started_late`
  starts `run_batch` with a stand-in child that starts a process just
  after Cancel's list is taken. Without the fix the process still ran 10 s
  later (2 runs of 2); with it, it ends.
- **After the fix:** no process left in 4 runs of `pytest tests/gui -n 4`
  and 20 runs of the cancel test beside them; 10 piped runs with `-s`
  ended in 10 s each. In 12 traced runs the pool started a worker after
  Cancel's list in 2, and the group ended it both times.

## The GUI thread outranks the 3D View's software drawing (SRelD K-40, 2026-11-24)

The item of `BACKLOG.md` "Next release": the 3D View's move into its own
window or back took 64.0 and 72.7 ms on the Windows runner (release run
45148067729), against the plain 50 ms limit. Worked on branch
`fix/3d-view-move` from `develop` at `bb00914`.

- **The cause is not the move's own work.** On Linux the move takes 3 to
  5 ms of the GUI thread's processor time (detach: `_swap` 0.6 to 1.1 ms,
  `setWindowFlags` 0.9 to 1.3, `_show` 0.8 to 3.0, the rest under 1;
  attach: `hide` 0.4 to 1.2, `_swap` 1.2 to 1.9). No native window or
  render widget host is made again: under the offscreen platform Qt
  Quick uses its software back end (the platform has no RHI-based
  rendering, on Windows too), so the web view's `QQuickWidget` gets no
  `WindowAboutToChangeInternal` or `WindowChangeInternal` event; only the
  view's own offscreen window is made and closed (one `PlatformSurface`
  and one `WinIdChange` event per move). Hiding and showing the web view
  takes 0.1 to 0.2 ms.
- **The cause is the wait for a processor.** The move's wall time minus
  its thread time is spent in the run queue (Linux `schedstat`): with
  four busy processes beside it, one move took 27.6 ms, 5.1 ms on the
  processor and 23.9 ms waiting, and the slowest of 16 took 75.8 ms with
  at most 6 ms on the processor. Thermal and Budgets moves do not wait
  so. After each move the 3D View's page draws its new size in software,
  on every processor: per move 240 to 255 ms of processor time in the
  app's process (four `llvmpipe` threads about 40 ms each, the GPU
  thread 40 ms, the GUI thread 20 to 25 ms) and 30 ms in the page's
  processes.
- **On Windows the drawing threads outrank the GUI thread** (a
  diagnostic test on the Windows runner, CI run 45296869864, thread
  priorities read with `GetThreadPriority`). The page draws with ANGLE
  on WARP ("Microsoft Basic Render Driver"), 30.7 ms a frame at reduced
  quality. In 16 moves four WARP threads used 172 to 250 ms each at
  "above normal" priority, as did Chromium's GPU, compositor and IO
  threads; the GUI thread (`CrBrowserMain`) was at "normal". Windows
  runs a higher priority first, so while the page drew, the GUI thread
  got no processor: the slowest move took 56.2 ms. In the same process,
  with the GUI thread at "above normal" the slowest of 16 moves took
  10.4 ms, at "highest" 7.4 ms; with 400 ms between moves, 10.4 ms; with
  the globe hidden (map only), 6.2 ms. Linux as root shows the same: the
  same threads at nice -8 (Chromium may lower them there), the GUI thread
  at 0.
- **Decision: the GUI thread gets the drawing threads' priority**
  (`background_threads.install`: `QThread.Priority.HighPriority`, which is
  "above normal" on Windows; on Linux nice -8 where the process may
  lower it, which needs root, as for Chromium). **Why:** the GUI thread
  must not wait for the 3D View's drawing ("Never freeze"); equal
  priority is enough (10.4 ms) and does not put the GUI thread above
  Chromium's own threads, as "highest" would.
- **The workers take the GUI thread's priority, as before.** A
  `QThread` started with `InheritPriority` (the default) gets the
  priority of the thread that starts it, and on Linux a new thread gets
  its nice value. **Why:** the GUI thread and the workers keep their
  order. The first version started the window's workers at normal
  priority (a `WorkerThread` base for 24 thread classes and a
  `worker_pool` for 5 pools), so that a run would not outrank other
  programs. Both Windows CI runs with it lost a test process ("node down:
  Not properly terminated", no traceback; in `test_display_units.py` in
  run 45304662719 and in `test_design_rules.py` in run 45314703069),
  against none in the 19 Windows runs before. Windows runs the higher
  priority first, so a busy GUI thread could starve a worker below it;
  a test that waits 10 s for its threads, then deletes one that still
  runs, ends the process. The cause is not proven, so the change was
  dropped. **Trade-off:** a run or a study now runs "above normal"
  beside other programs, like the GUI thread and Chromium's drawing.
  **The owner kept this trade-off (2026-11-24, "as per your
  recommendation").**
- **Decision: the page draws each new size once.** The window's
  `resize` event and the page's `ResizeObserver` both reported a move's
  new size, and each made a frame of the same size. `MV.onResized` now
  applies a size only when it is new. **Why:** the second frame showed
  nothing new and took the processors for about 30 ms on the Windows
  runner. Per move the page's processor time fell from 240 to 255 ms to
  123 to 137 ms (Linux). What the view shows is unchanged: the last
  frame of each move is drawn at the host's size, as before.
- **Not done:** no change to how a view moves (its container, its native
  window, a deferred show). The measurements show no cost there to cut.
  No Chromium flag either: CI sets `QTWEBENGINE_CHROMIUM_FLAGS` itself,
  which replaces the app's flags.
- **After the fix**, on the Windows runner (CI run 45304662719): the
  move test's protocol ten times in one process, 60 moves of each view:
  the slowest 3D View move 13.6 ms (5.4 to 13.6 per run), Thermal 3.7 ms,
  Budgets 8.6 ms; the GUI thread at "above normal", and no thread that
  worked during the moves above it. On Linux, with four busy processes
  beside it, the slowest of 80 moves took 7.5 to 9.3 ms in four runs
  (22.9 to 35.8 ms before).
- **Tests:** `test_no_thread_that_draws_the_3d_view_outranks_the_gui_thread`
  and `test_the_3d_view_draws_each_new_size_of_its_page_once`
  (`tests/gui/test_breakout.py`), and one in
  `tests/gui/test_background_threads.py`. The first two fail without the
  fix. The move test is unchanged: a plain 50 ms per view. In CI run
  45314703069 (Windows) the move test and the two new tests passed.

## Monte Carlo phase C: the order of the dispersions (2026-11-24)

The owner answered Q6 of [`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md)
(§9): which phase C dispersions come first.

- **Decision MC-36: the order of the phase C dispersions** (C1, the
  owner's answer to Q6). The dispersions of item C1 are built in this
  order:
  1. Atmospheric density: a scale on the density, or on F10.7 and Ap.
  2. Maneuver execution errors: the magnitude and the direction of the
     Mission Sequence's impulsive and Lambert burns. The Mission Sequence
     draws them, because the Controller cannot reach a command.
  3. Thruster force and misalignment.
  4. Reaction-wheel friction and bias.
  5. Propellant load and centre-of-mass offset.

  Each item starts with a short spike: read the code of the app and of
  Basilisk 2.12.0 first, then choose the design and record it here.
  **Why:** the owner's order. Density is first: it is the largest
  uncertainty of a low-orbit decay and needs no Mission Sequence.

## Monte Carlo phase C, item 1: the atmospheric density dispersion (2026-11-24)

The first dispersion of C1 by the owner's order (MC-36). The spike is
§6.1 of [`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md).
The work ran without questions. The choice of meaning in MC-37 was
provisional (Q9); **the owner confirmed it on 2026-11-24 ("as per your
recommendation"): a scale on the density only, no F10.7 and Ap
dispersion.** Schema step 7 to 8. The golden files of the 37 templates are byte-identical.

- **Decision MC-37 (Q9, confirmed by the owner on 2026-11-24): a scale
  on the density that drag reads.**
  - The quantity is `density_scale`, a number with no unit: each run's
    drag reads the atmosphere model's density times the drawn scale.
    1 is the model's own density. Kinds: `uniform` (bounds) and
    `normal` (mean, standard deviation, optional bounds).
  - It applies to the three atmosphere models (`nrlmsise00`,
    `exponential`, `tabular`) and to the sphere and the facet drag.
    **Why:** the owner offered "a scale on the density, or on F10.7 and
    Ap". A density scale is physically the same thing for every model.
    A scale on F10.7 and Ap acts on NRLMSISE-00 only, changes the
    density by no fixed factor, and makes synthetic space weather, which
    the user requirement "real data only" forbids. This is the safer of
    the two meanings. Q9 asked the owner if F10.7 and Ap are wanted
    too; the owner answered "as per your recommendation": not wanted.
  - **How:** a Python `SysModel`, `engine.density_scale.DensityScale`
    (task priority 385), between the model (390) and the drag (100). It
    reads each spacecraft's `AtmoPropsMsg` and writes a copy with the
    density times `scale`; the temperature is unchanged. The drag
    effectors and the atomic-oxygen recorder read the copy. **Why:**
    Basilisk 2.12.0 has no parameter that scales the density of every
    model (`MsisAtmosphere` has none; `DragDynamicEffector`'s
    `densityCorrection` is a state of the dynamics). The message is the
    one place that all models and both drag effectors share. No change
    to Basilisk. The Cd proxy was not taken: it is not the density, and
    the label would mislead.
  - The service builds the module only when asked
    (`SimulationService(density_scale=True)`): `engine.monte_carlo`
    asks for a batch whose scenario has the quantity, and so does a case
    run again. Every other run is built as before. **Why:** a plain run
    keeps its models, their order and their RNG seeds; the golden files
    do not change. At scale 1 the run is identical to a run without the
    module (a test compares every position).
  - One draw per run, constant during the run, the same for every
    spacecraft with drag. **Why:** one atmosphere per run; the simplest
    model of a density model's error. A density error that changes in
    time is not built (see `docs/reference/limitations.md`).
- **Decision MC-38: the schema and its checks** (schema 8).
  - `density_scale` belongs to the atmosphere, not to a spacecraft: its
    `spacecraft` is empty (`""`). A name there is refused. **Why:** one
    scale for every spacecraft with drag. A scale per spacecraft would
    give two spacecraft in one atmosphere independent errors.
  - Refused, never drawn and ignored (`Scenario.validate`,
    `schema.scenario.density_scale_refusal`; the engine checks again
    when it builds the dispersion): no spacecraft with drag; a central
    body other than the Earth; an atmosphere model outside
    `DENSITY_SCALE_ATMOSPHERE_MODELS` (today every model is in it); two
    density scales; a bound below 0; a mean of 0 or below. **Why:** a
    draw that changes nothing would show a spread that is not there.
  - A normal draw without bounds is held at 0 or above (bounds
    [0, inf], the clip of Basilisk's `NormalDispersion`). The module
    stops a run whose scale is negative or not finite. **Why:** a
    negative density has no meaning.
  - A uniform scale with equal bounds gives that value
    (`engine.monte_carlo._UniformDensityScale`). Basilisk 2.12.0's
    `UniformDispersion` divides by the half-width and fails the run when
    the bounds are equal. The form starts a new scale at [1, 1]. The
    subclass takes the same one number from `random`, so the draws after
    it do not change. **Why:** a fixed scale (for example 1.5 in every
    run) is a valid study.
  - Schema step 7 to 8, version only, as the steps to 6 and 7. The 37
    templates change only on their `schema_version` line;
    `tests/data/scenario_hashes.json` is recorded again (74 values);
    `docs/changes.md` says why. A version 8 file does not open in
    2.15.0; a build at version 7 also refuses the quantity by its name.
- **Decision MC-39: where the scale shows.**
  - The drawn value's label is `atmospheric density scale [-]`, with no
    spacecraft in front. `[-]` is the app's mark for "no unit", as for
    the drag coefficient. It reaches the batch summary, the Runs table
    and its CSV, the statistics and the sensitivity, and the report like
    every drawn value. The report's dispersions table names the owner
    "atmosphere".
  - GUI (Scenario › Monte Carlo): `density_scale` is in the quantity
    list; the form hides the spacecraft row for it; a scale the user
    picks starts at 1 with no spread; the list shows
    "atmosphere: density_scale (uniform)". The wizard's group heading
    says "Dispersion: atmosphere density scale".
  - The command line and the API list no quantities, so they do not
    change. `monte-carlo` writes the scale in its Runs CSV and report,
    and ranks it among the correlations it prints.
  - Template 37 does not get the dispersion. **Why:** its claims
    (MC-34: the verdicts, the bound, the correlations) were measured
    without it, and every golden file stays byte-identical. A template
    can show it later.
- **Decision MC-40: tests changed for this work.** Three tests pin the
  schema version: two in `tests/test_scenario_schema.py`
  (`CURRENT_SCHEMA_VERSION == 8`, and a saved seed at version 8) and one
  in `tests/test_migrations.py` (the step from 6 to 7 now ends at the
  current version, as the step from 5 to 6 already did). No GUI test reaches a widget another way.
  `docs/ui/TEST_CHANGES.md` lists the new tests. **Why:** CLAUDE.md: a
  pinned version moves with the schema; no check is weakened.

## Pointing error budget: scope B built (2026-11-24)

The owner answered the design's section 7 on 2026-11-24
(`docs/developer/pointing-error-budget-design.md`): scope B; no default
probability level ("TBD"); per axis plus a line-of-sight (half-cone)
value from two axes by a stated rule, in this step; the window share
rule for periodic contributors (PE-7); a "Pointing" tab of the Budgets
area, after Mass. **PE-1 to PE-9 are final** with these answers. This
step builds scope B on branch `feature/pointing-budget`. The choices
below go beyond PE-1 to PE-9; each has its reason. Clean room as PE-3:
only the public concepts of ECSS-E-ST-60-10C, in our words; no other
tool's name, user interface, file format, text or numbers.

- **PE-10. The line-of-sight rule.** About one axis the value at
  probability P is `|mean| + k std`, with `k` the two-sided normal factor
  (`P(|X| <= k) = P`). About the line of sight (a half-cone) it is
  `sqrt(mean_a^2 + mean_b^2) + max(std_a, std_b) sqrt(-2 ln(1 - P))`
  from the two body axes across it. **Why:** the radius that holds P of
  a circular two-axis Gaussian is `std sqrt(-2 ln(1 - P))`; with the
  larger deviation for both axes the radius is not smaller than the true
  one, and the mean adds by the triangle inequality. The rule is exact
  for equal deviations and no mean, and conservative otherwise. The
  root-sum-square of the two per-axis values is not used: below about
  P = 0.8 it is smaller than the true radius (at one sigma it holds 63 %,
  not 68 %). The body axis of the line of sight is `pointing.line_of_sight`
  (`x`, `y` or `z`); without it a half-cone value is "TBD".
- **PE-11. The mean share of a periodic contributor is a bound.** For a
  sinusoid of period T and a window t, `r = t / T`, the share is 1 while
  `pi r <= 1`, else `1 / (pi r)`. **Why:** the exact largest window mean,
  `|sin(pi r)| / (pi r)`, falls to zero at whole periods, so a period
  that is not exactly known could make a real term vanish. The bound is
  never below the exact value.
- **PE-12. The relative share is exact; drift and reproducibility take
  twice the mean share.** Relative: the largest distance between a
  sinusoid and its window mean, over every phase and instant:
  `1 + |sin(pi r)| / (pi r)` from one period on, and below it the largest
  over 720 phases refined by a golden-section search (half a period:
  `sqrt(1 + 4 / pi^2)`). The window is the stability time when it is
  given, else the observation period. Drift and reproducibility: the
  change of the window mean between two windows is at most `2 s_mean`,
  whatever their distance. **Why:** the relative share does not fall to
  zero, so the exact value is safe; the bound for drift needs no new
  field (the distance between the windows), and it is conservative.
- **PE-13. Three distributions: gaussian, uniform and sinusoidal.** The
  spread is a 1-sigma, a half-width or an amplitude; its standard
  deviation is the spread times 1, `1 / sqrt(3)` or `1 / sqrt(2)`.
  **Why:** the design's "another bounded shape"; a periodic error is
  usually given by its amplitude, and entering it as a uniform half-width
  would understate it by 18 %.
- **PE-14. The statistical interpretation is recorded, not used.** The
  sum is the same for temporal, ensemble and mixed. **Why:** the design
  gives no rule that depends on it in scope B; a rule invented here
  could claim more than is known. The tooltip and the manual say so.
- **PE-15. The scenario's sensors (option B).** Add Scenario Sensors
  adds each star tracker, gyroscope and sun sensor of the spacecraft
  that the list does not hold yet (by the sensor's name), as a knowledge
  contributor, random, gaussian, the same about each axis:
  - star tracker: its 1-sigma `noise_arcsec`;
  - sun sensor: its output noise as an angle, `noise_std / sin(45 deg)`
    in radians, then arcsec. 45 deg is the angle at which the device
    catalog derives its sun sensors' output noise from their angular
    accuracy, so this undoes that step;
  - gyroscope: "TBD", with its rate noise in the source text. **Why:**
    `gyro_noise_rad_s` is a rate; the angle error it gives depends on
    the time between attitude fixes, which the scenario does not state.
    A time chosen here would be an invented number.

  The source is the catalog product (its name and address) when the
  sensor's name names a product (`idm_devices.catalog_product`) and the
  value is that product's; else the value's place in the scenario
  (`scenario: sat.sensors[st-1].params.noise_arcsec`). A sensor without
  its noise parameter gives "TBD" (the run models no noise for it).
  **Why:** a value is attributed to the catalog only when both its name
  and its value say so; matching by value alone could name the wrong
  product (several star trackers share 10 arcsec).
- **PE-16. A pointing budget alone.** Add Pointing Budget on a
  spacecraft without a budgets section makes a section with the pointing
  budget and nothing else (no bus, no placeholder power numbers). The
  power budget then lists no input and gives no finding when no item has
  a power mode (`analyses.power_budget._inputs`). **Why:** before, such a
  section gave two findings ("the distribution loss is not given...")
  about a power budget that does not exist. A section with a powered item
  is unchanged.
- **PE-17. The format step.** The budgets section's own version goes
  from 1 to 2 (`BUDGETS_VERSION`); this step does not change the
  scenario's schema version (8 since the density dispersion, MC-37 to
  MC-40; the two steps are independent and do not clash).
  `schema.budgets.migrate_section` steps a version 1 section to 2 when
  any loader reads it (`budgets.from_dict`, so the file loader and
  `Scenario.from_dict` both do); the step only sets the version, as the
  scenario's steps 4 to 5 and later did. A newer version is refused by
  name. **Why:** the section has its own version for this; the templates
  have no budgets section, so no template, golden file or recorded hash
  changes (checked: every template saves byte for byte as its file).
  2.15.0 refuses a version 2 section with its usual message.
- **PE-18. The selection table, completed.** The design names bias,
  random, periodic and drift; this step fixes every cell
  (`engine.pointing_budget.SELECTION`): bias: absolute and mean; random:
  absolute and relative; periodic: absolute in full, the others by its
  share; drift: absolute, mean, drift and reproducibility; transient:
  absolute, mean and relative. The share scales the contributor's mean
  and its deviation alike. An axis left out of a contributor's means or
  spreads means "it does not act about this axis"; a placeholder is
  "TBD". **Why:** a slow drift is in the error at any instant and in a
  window's mean; a short transient moves the instant, the window's mean
  and the jitter, but not the mean of a later window. One share for both
  parts keeps one rule per cell; a noise with a constant offset is two
  contributors (a bias and a random term).
- **PE-19. The report and the command line.** `spacemissionstudio
  budgets SCENARIO --pointing` prints the result table, then per
  requirement each contributor that enters it with its share and rule,
  and why a value is "TBD"; with `--csv`, the result rows and the term
  rows as CSV. Copy as CSV on the tab gives the same CSV with the
  scenario's provenance. `api.pointing_budget(scenario)` returns the
  budget. **Why:** as the power budget (`budgets`, `--csv`,
  `api.power_budget`); one more flag, not a new command. The "budget
  report" of the merge plan's phase 5 does not exist yet, so the tab's
  CSV and the command are the report for now.
- **PE-20. The tab.** Requirements and contributors are `EditableTable`s;
  the result is a `DataTable` with each status an icon and a word
  (met, not met, TBD, no contributor), and picking a result row shows
  its contributors with their share and the reasons for "TBD". A
  contributor has one Source column for all its values (an edit sets
  each value's source; "several" when they differ). The result is
  computed on the GUI thread, in the event after the tables are filled:
  for 12 requirements and 30 contributors the tables take about 15 ms
  and the result about 12 ms on the development machine (25 to 33 ms in
  one step, so two steps leave room on a slower runner); the test's
  limit is 50 ms for each step. **Why:** the owner's design rules; one
  source per contributor keeps 15 columns readable, and the computation
  is too small for a worker.

**Tests changed** (`docs/ui/TEST_CHANGES.md`): the Budgets area's tab
list gains Pointing; two version pins of `tests/test_budgets_schema.py`
and the fixture section's version follow the version step. No assertion
is weakened.

## A Monte Carlo plot page that Windows holds is deleted later (2026-11-24)

CI on PR #325 (`8b24d50`, push run 45360519117, job "platforms
(windows-latest)") failed
`test_the_plots_of_a_batch_of_100000_runs_take_under_50_ms_of_the_gui_thread`:
the page shown before (`monte_carlo_insight_4.html`) was still in the
plot folder beside the newest one. The same job passed in the pull
request's run on the same commit and on `develop`.

- **The cause.** `InsightPlot` deletes the page shown before as soon as
  it loads the next one. On Windows the web view can still hold that
  file open (it was still reading the 5 MB page), so the delete fails,
  and `_remove` ignored the error: the file stayed until the plot's
  folder was removed.
- **Decision: a page that cannot be deleted is tried again** every
  250 ms, at most 40 times (10 s); then it stays until its folder is
  removed, as before. **Why:** the web view lets the file go once it has
  the next page; a fixed retry needs no new signal from the web view
  (`loadFinished` can stall on some platforms, `test_results_widget.py`).
- **Tests:** the batch test now waits (up to 10 s) until only the newest
  page is left, instead of checking at once; it still requires the older
  pages to be removed. New:
  `test_a_page_the_web_view_still_holds_is_deleted_a_little_later` makes
  the first delete fail as Windows does; it fails without the retry and
  passes with it.

## A uniform dispersion with equal bounds is that value (MC-41, 2026-11-24)

Found while building the density dispersion (MC-37): Basilisk 2.12.0's
`UniformDispersion.generate` and `UniformVectorCartDispersion.generate`
divide by the half-width of the bounds to note the draw's place in them.
With equal bounds every run failed with a `ZeroDivisionError`. The form
starts a new dispersion at [nominal, nominal] (transparency audit 3.7), so
an untouched new dispersion of the dry mass, the drag or SRP coefficient
or the body rate failed the whole batch. Reproduced on template 25 (one
run, dry mass uniform [150, 150]: run 0 failed).

- **Decision MC-41: equal bounds give that value.** A new
  `engine.monte_carlo._UniformDispersion` subclass takes equal bounds: the
  draw is the bound, it still calls `random.uniform` once (so the draws
  after it are the same as before), and it notes "0.0 %" as its place in
  the bounds. The dry-mass class and the density scale's class
  (`_UniformDensityScale`, MC-37) now derive from it; the drag and SRP
  coefficients use it. The uniform body rate does the same per axis
  (three draws, nine notes, as Basilisk's class). **Why:** a range with
  no width has one meaning, the value itself; refusing it in the schema
  would refuse what the form itself makes, and the runs of an existing
  batch with wider bounds draw exactly what they drew before.
- **Not changed:** the orbit elements (NumPy's uniform takes equal
  bounds), the uniform attitude (no division), the normal draws (a
  deviation of 0 is already handled by Basilisk). No scenario field
  changed: no schema step. No template has equal bounds (each would have
  failed), so every golden file is unchanged.

## The owner confirmed the Monte Carlo answers and the pointing choices (2026-11-24)

The owner answered "as per your current answer" to each of Q1 to Q8 of
[`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md), and "as
per your recommendations" to the open choices of the pointing error
budget (scope B). No code changed except the source text of one
parameter.

- **Monte Carlo: MC-11 to MC-15, MC-17, MC-27 and MC-34 are final.**
  Q1: a crashed run counts as not meeting every requirement (MC-11).
  Q2: the requirements and the seed in separate schema steps (MC-12).
  Q3: a case is not run again after the scenario changed (MC-17). Q4: the
  confidence per requirement, no default (MC-13). Q5: exit status 5
  (MC-14). Q6: the order of the phase C dispersions (MC-36, already
  final). Q7: template 37 (MC-34). Q8: the percentiles 1, 5, 50, 95 and
  99 % and the labelled "mean +/- 3 standard deviations" lines (MC-15,
  MC-27). The parameter `monte_carlo.percentiles` now names the owner's
  answer as its source instead of "TBD"; its value is unchanged.
- **Pointing budget: PE-12, PE-13 and PE-15 are confirmed:** drift and
  reproducibility at twice the mean share, the sinusoidal distribution,
  and the sun sensor's 45 deg rule.
- **PE-14 stays as it is:** the statistical interpretation is recorded
  and does not change the sum, until scope C (indices measured from a
  run) gives a reason to use it.
- **PE-21: a gyroscope's angle error from a time between attitude
  fixes.** The owner chose the recommendation: the pointing budget gets
  a sourced "time between attitude fixes [s]" with no default ("TBD"
  until set). With it, Add Scenario Sensors gives a gyroscope the angle
  error its rate noise builds up over that time, instead of "TBD". The
  rule (random walk of the device catalog's noise, which is stated for a
  1 s tick) and the field are built as a backlog item of "Next release".

## Templates for every feature, batch A: templates 39 to 42 (2026-11-24)

The owner wants at least one template for every feature of the tool. The
37 templates on `develop` give every orbit as classical elements and use
only NRLMSISE-00. None uses `constant_thrust`, `navigation_error`, the
`velocityPoint` mode or a `magnetometer` sensor. Batch A adds four
templates for these gaps. Number 38 is kept for the Budgets template (a
separate change). No scenario field changed, so there is no schema step.
The golden files of templates 01 to 37 are byte-identical; each new
template has its own, recorded with `scripts/update_golden_outputs.py
39_ 40_ 41_ 42_ --write`.

- **Decision TPL-A1: what the four templates show, and how their values
  are sourced.** The rule: a value comes from a named source in the app,
  or it is labelled illustrative or synthetic in the generator and in
  the description. No source is invented.
  - **39, orbit inputs.** Three 150 kg satellites, orbit only, no drag.
    - tle-sat: a **synthetic** TLE (catalogue number 99999, no
      international designator, no drag terms, epoch the scenario's,
      51.64 deg, e 0.0004, 15.5 revolutions a day). The generator builds
      each line field by field and computes the checksum
      (`_tle_line`). **Why synthetic:** a real TLE needs a fixed
      historical record that we can cite, the repository holds none,
      and the template must not fetch anything. A TLE more than 3 days
      from the scenario epoch also gets a warning. A synthetic set at
      the epoch avoids both, and it is labelled synthetic.
    - state-sat: an **illustrative** Cartesian state, the perigee of a
      500 x 1500 km orbit at 63.4 deg, with the speed from the vis-viva
      equation and Basilisk's Earth constants
      (`spacemissionstudio.constants`), rounded to 1 m and 1 mm/s.
      **Why:** it is consistent by construction, and the critical
      inclination gives a check (the perigee holds).
    - elements-sat: template 22's 550 km Sun-synchronous orbit.
    - The description points to `ccsds-import` and **Import CCSDS
      OPM/OMM...** for an orbit file.
  - **40, continuous low thrust.** Two 150 kg satellites at 400 km with
    drag from the bundled space weather (2030), three days. ep-sat has
    `constant_thrust` along the velocity (VNB [1, 0, 0]); twin-sat has
    none. The thruster values are the **device catalogue's ENPULSION
    MICRO R3** (`engine/device_catalog.py`: 1 mN, Isp 3000 s, 1.3 kg).
    **Why a twin:** the claim "the thrust raises the orbit" is then a
    comparison in one run. The fuel use shows in the run's
    `constant_thrust.propellant_remaining` and `delta_v` series and in
    the command line's run summary.
  - **41, velocity pointing and navigation errors.** Template 07's
    microsatellite on three wheels in `velocityPoint`, with a star
    tracker, an IMU and a magnetometer (the **device catalogue's MM200**
    noise), for 0.07 day in March 2027. **Why 2027:** the World Magnetic
    Model 2025 is valid from 2025.0 to 2030.0, and the 2030 epoch of the
    other templates is at its end. The navigation errors are
    **illustrative** (attitude 0.002 deg a step within 0.02 deg, rate
    0.0001 deg/s within 0.001 deg/s, position 1 m within 10 m, velocity
    0.01 m/s within 0.1 m/s, seed 41), of the order a star tracker, a
    gyro and a GNSS receiver give. A first draft had the rate bound at
    0.005 deg/s (the values of `tests/test_navigation_error.py`): the
    pointing error was then 0.25 deg, and other draws moved the wheel
    speeds by 0.84 % of their scale (see TPL-A3). With 0.001 deg/s the
    error is about 0.07 deg and other draws move them by 0.22 %.
  - **42, other atmosphere models.** One 150 kg satellite at 350 km, two
    days from 1 October 2024, drag from the **tabular** model with
    NRLMSISE-00's nominal profile (`engine/atmosphere_tables.py`, a
    table Basilisk ships). **Why this table:** the US Standard
    Atmosphere stops at 86 km and Earth-GRAM 2016's profile at 200 km.
    **Why October 2024:** near the maximum of solar cycle 25, so
    NRLMSISE-00 with the observed space weather ("Try changing") gives
    about seven times the decay of the fixed profile; in January 2030,
    at 320 km, the two differed by about 15 %. The exponential model shows in "Try
    changing" only: at 350 km it gives no drag. The End of Life
    estimate reads the same table (re-entry after about 350 days at
    Cd 2.2).
  - Every spacecraft is 150 kg, the class the app is for
    (`tests/test_scenario_templates.py`).
- **Decision TPL-A2: the claims tests.** `tests/test_template_claims.py`
  has one test per template. Each checks what the description says:
  39, the TLE spacecraft's mean semi-major axis against SGP4's (0.5 km)
  and its inclination in TEME of date (0.01 deg), the state vector's
  apsides and its fixed perigee; 40, the rise and the fall, the gap
  against Gauss's equation (2 %) and the propellant against F t / (Isp
  g0); 41, the true pointing error against the bound the errors imply
  (the attitude bound as a rotation, plus 4 x P/K x the rate bound, plus
  0.01 deg), and below 0.01 deg without errors; 42, the tabular decay
  against NRLMSISE-00's and the exponential model's, and the two
  lifetimes. **Why bounds for 41:** another C++ standard library draws
  other errors (TPL-A3). Eight seeds gave 0.064 to 0.076 deg, against
  the implied 0.104 deg.
- **Decision TPL-A3: a navigation error is noise in the golden
  comparison.** `simpleNav` draws its errors with Basilisk's
  GaussMarkov, from `std::normal_distribution`, as the sensors do. So
  on another standard library (Windows) template 41 draws other errors.
  `tests/golden_capture.py` now treats a `navigation_error.` series like
  a `sensor.` one: compared value by value only on the library that
  recorded it, elsewhere by its count. The attitude, rates, wheels and
  torques that the errors steer are still compared, to the other
  library's 1 %. Measured here with six other seeds as a stand-in for
  another library: at most 0.22 % of scale (wheel speeds). No existing
  template has a navigation error, so no existing comparison changes.
  A new test in `tests/test_golden_outputs.py` checks the rule.
- **Decision TPL-A4: the records.** Each template has a Customize wizard
  (39: state-sat's perigee and apogee, the state made again at the
  perigee; 40: thrust, specific impulse, propellant; 41: the attitude
  and rate bounds, the step kept at a tenth of the bound or less, and a
  duration page from 0.01 day; 42: the orbit, the drag area, the
  duration), a row in the templates' README, a place in the learning
  path, and `tests/data/scenario_hashes.json` gained its two hashes. A
  new page, `docs/reference/template-coverage.md`, lists each feature
  with its templates and the gaps for batch B (`BACKLOG.md`). Two tests
  pin the number of templates; only that number changed, from 37 to 41
  (`docs/ui/TEST_CHANGES.md`). The repository's root `README.md`
  (outside `SpaceMissionStudio/`) still says 36 templates: it is part of
  the Basilisk framework's tree, which this work does not change.

## Template 38: the Budgets area (2026-11-24)

The owner asked: "I need a template for the budgets feature". No template
filled a spacecraft's `budgets` section (equipment list, system modes,
power budget); only template 32 had a model mass budget. The work ran
without questions. No scenario format step: the scenario stays at schema
version 8 and the section at `BUDGETS_VERSION` 1. The golden files of
templates 01 to 37 are byte-identical; template 38 has its own.

- **Decision TB-1: one new template, "38 - Budgets: equipment list,
  power, mass and propellant".** Template 22's orbit (550 km,
  Sun-synchronous, 10:30 LTAN), environment and Berlin station; one
  spacecraft, `eo-sat`, orbit only, one day at 30 s (a run takes
  seconds). **Why:** the owner asked for a small LEO satellite that runs
  in seconds. A new template keeps the claims and golden files of the
  others as they are.
- **Decision TB-2: what the template shows.** An equipment list of 12
  items over nine subsystems (structure, power, ADCS, OBC, comms,
  payload, thermal, harness, propulsion), each with a mass, an S-120
  column and a maturity; power modes for 8 of them (the heaters with a
  duty cycle per power mode); two buses (platform, payload); four
  system modes (safe 0.05, nominal 0.65, imaging 0.2, downlink 0.1)
  whose duty cycles add up to 1, so the Power page shows the duty-cycle
  average; a power margin for each of the six maturity categories, a
  system margin and a distribution loss. No placeholder: the Power badge
  says "Complete". **Why:** the owner's list; a complete budget shows
  every row and column, and every page of the area (Equipment, Power,
  Mass, Pointing, Propellant) has numbers. The description tells the user to clear the
  camera's imaging power to see the placeholder behaviour, instead of a
  "TBD" in the file.
- **Decision TB-3: the 3D model holds all 12 items.** Each model part
  (two for the solar arrays; the units, the heaters and the harness
  hidden inside the bus) takes the mass, the S-120 column and the
  maturity of its list item, from one table in the generator
  (`_T38_EQUIPMENT`), and every item says `mass_in_model: true`. The model has the AIAA S-120-2006 policy, an
  illustrative 150 kg mass limit and an illustrative 1.3 x 1.5 m
  cylinder for the launcher, both with a source that says so. **Why:**
  the run's dry mass comes from the model and the propellant budget
  uses it: 110.3 kg, the list's total, in the class of 100 to 500 kg
  that every template flies. With only the structure and the arrays in
  the model, the run would fly 52 kg. An item outside the model would
  also give the Mass page an "equipment list" line, and
  `tests/test_budgets_mass_and_findings.py` requires that no template
  has one (it guards the golden texts of the budgets feature); this
  template changes no test for it.
- **Decision TB-4: a station keeper and a propellant budget.** A 1 N,
  220 s station keeper with 6 kg of propellant and a 15 km deadband (as
  template 32: it does not fire in a day); a propellant budget of five
  years with an 8 kg tank, 220 s, injection errors of 10 km and
  0.05 deg, and three collision avoidances. **Why:** the Propellant page
  then estimates the orbit control from the drag without a run, and the
  Mass page has a propellant line. The budget takes about a minute: it
  solves the re-entry, as for the other LEO station keepers.
- **Decision TB-5: every number of the section is an example, and its
  source says so.** The source text is the one of the budgets test data
  (`tests/data/budgets`): "Synthetic example value; not from a data sheet
  or a standard." The station keeper, the propellant budget, the mass
  limit and the envelope have no source field; the generator's comments
  and this entry say that they are examples too. The S-120 growth
  allowances are not entered: the mass budget takes them from the
  standard (`config.materials`). No number, text or user interface comes
  from another tool. The margins and efficiencies were chosen so that
  they are not those of the System Budget Studio example in the test
  data. **Why:** the owner's rule: never invent a source. A number that
  only illustrates says so.
- **Decision TB-6: a small pointing example.** The section has a
  `pointing` part (budgets section version 2): the line of sight along
  body z (the camera's), three requirements (the absolute error of the
  line of sight, 60 arcsec; the relative error about x over 1 s in
  60 s, 15 arcsec; the absolute knowledge error about x, 15 arcsec; each
  at 0.95 in the imaging mode) and five contributors (star tracker
  noise, camera alignment, attitude control error, wheel jitter, a
  thermal distortion with a 5700 s period), each linked to its item
  where it has one. All three requirements are met. **Why:** the brief
  asked for it if the pointing budget was on `develop`. Pull request
  #325 was not merged when this work started, and was merged while it
  ran; the coordinator then asked for the example. `develop` was merged
  into the branch (no rebase).
  `tests/test_budgets_schema.py::test_a_scenario_without_budgets_saves_as_before`
  required that no template has a section. It now names template 38 as
  the one template with a section and checks that it has one; every
  other template is checked as before, and every template still saves
  byte for byte (TB-8).
- **Decision TB-7: the Customize wizard and two small fixes.** The
  wizard offers the system power margin, the distribution loss, the mass
  limit, the tank capacity and the duration; a value changed there keeps
  its source, as an edit in the Budgets area does. The 3D model page's
  note that names every part now wraps: with 11 parts it made the page
  scroll sideways at 1280 px (`tests/gui/test_forms.py`). **Why:** every
  template has a wizard (`tests/gui/test_template_wizard.py`); the note
  is the only widget that grew with the number of parts.
- **Decision TB-8: tests changed for this work.** Three counts of
  templates move up by one, from 41 to 42 now that templates 39 to 42
  are on `develop`: two in `tests/gui/test_home.py` (the cards, and the
  filter's "4 of 42" and "42") and one in
  `tests/test_monte_carlo_statistics.py`. Each test changes only the
  count it pins. One test pinned "no template has a budgets section"
  (`tests/test_budgets_schema.py`, TB-6): template 38 is now its one
  named exception, which must have a section; no check of the other
  templates is removed. `docs/ui/TEST_CHANGES.md` lists them and the
  new tests. **Why:** CLAUDE.md; no check is weakened. The owner may
  want to confirm the change to the budgets schema test.

## Templates in categories (2026-11-24)

The owner: Home shows the templates by number (01 to 37), and that is
chaotic, because the numbers only tell in which order the templates were
added. Now the templates are in categories, and in each category from
simple to advanced. The owner made TC-1 and the list of TC-2; the work
made the three changes to that list and the other decisions. No schema
change; the golden files are byte-identical.

- **Decision TC-1 (the owner): the numbers stay, and one module holds
  the order.**
  - The template numbers, the file names, the golden files and every
    "template 22" in the documentation stay. The numbers are
    identifiers, not an order.
  - `spacemissionstudio/scenarios/catalog.py` holds the categories in
    order, each with a title and a one-line description, and for each
    template file its category and its place in the category.
  - No field in the template files: it would need a schema step and
    change their hashes. No other `.json` file in the templates folder:
    the loaders read every `*.json` file there as a template.
  - `tests/test_template_catalog.py` fails when a template file has no
    entry (the message says to add it to `catalog.py`), has two, or when
    an entry names a file that is not there. Until it has an entry, Home
    shows such a file last, under "Other templates".
  - Places of the templates that other changes add: 38 (budgets) in
    "Spacecraft model, thermal and budgets"; 39 (orbit inputs: TLE,
    state vector), 40 (continuous low thrust) and 42 (other atmosphere
    models) in "Orbits and orbit keeping"; 41 (velocity pointing,
    magnetometer, navigation error) in "Attitude and control". The
    templates of batch B (43 and up) are not numbered yet. None of them
    was on `develop` when this work started.
- **Decision TC-2: the categories.** The owner's list, with three
  changes made after a read of each template's description:

  | Category | Templates, simple to advanced |
  |---|---|
  | Getting started | 22, 23, 01, 02 |
  | Orbits and orbit keeping | 18, 03, 04, 05, 24, 29 |
  | Maneuvers and Mission Sequence | 08, 16 |
  | Attitude and control | 06, 07, 15, 10, 11, 17, 12, 13, 14, 21 |
  | Power, communications and data | 19, 26 |
  | Spacecraft model, thermal and budgets | 28, 32, 27, 20, 33, 34 |
  | Operations planning | 35, 36 |
  | Uncertainty (Monte Carlo) | 09, 25, 37 |
  | Deep space and navigation | 30, 31 |

  1. **17 moves from "Maneuvers and Mission Sequence" to "Attitude and
     control", after 11.** Its description starts "Template 11's
     eight-thruster attitude control with a real fuel tank". It has no
     maneuver and no Mission Sequence: it shows the propellant that
     attitude thrusters use.
  2. **18 comes before 03 in "Orbits and orbit keeping".** 18 holds one
     value (the altitude) with one deadband against drag. 03 holds the
     longitude and the inclination with two kinds of burns against the
     Sun, the Moon, solar pressure and the gravity field. Simple to
     advanced puts 18 first, as the old learning path did.
  3. **15 comes after 07 in "Attitude and control" (it was after 14).**
     15 is the pointing of 06 with a moving target, the Moon: no
     hardware, a two-line description. The category now goes from
     pointing (06, 07, 15) to disturbance torques, thrusters and
     propellant, wheel momentum and estimation (10, 11, 17, 12, 13, 14),
     and ends with the facet model of 21.

  The other places stay as the owner gave them. 02 stays in "Getting
  started"; 34 stays in "Spacecraft model, thermal and budgets" although
  it has a thermal Monte Carlo, because its subject is the thermal model.
- **Decision TC-3: Home.**
  - One grid for all groups. A heading spans the columns; the cards of
    its category follow, from the left, and the next category starts on
    a new row. The heading is the category's title (body size,
    semibold) and its line (small, secondary), both painted as one line
    each, elided with a tooltip when the column is narrow. They add no
    word-wrap layout. 16 px above each heading after the first, 12 px
    (the grid's spacing) under it, 4 px between its two lines.
  - A heading is not a Tab stop. This fits Home's pattern: only the
    current card is a Tab stop, and the arrow keys move between cards.
    Left and Right go in reading order, also into the next group. Up and
    Down go one row up or down on the screen, across a heading, to the
    card in the same column, or to the last card of a shorter row.
  - The category filter is a combo box, "All categories" and then the
    categories, beside the text filter. A card shows when it passes
    both. Chips would add ten buttons, ten Tab stops and a row of
    their own. The combo box is as wide as its longest category, so the
    category picked is never cut short. It is the app's `ComboBox`
    (`gui/widgets.py`): the mouse wheel scrolls the page and does not
    change the category. A first version used a plain `QComboBox`, and
    `tests/gui/test_wheel_in_dialogs.py` found it.
  - When the filters match nothing, the empty state says so, with
    **Show all templates**, which clears both filters.
  - The count is the number of template files in the folder, "n of N"
    while a filter hides some. The app counted the cards it built, so on
    `develop` it said 37; the "Templates 36" the owner saw is most likely
    `docs/images/load_scenario_tab.png`, taken before template 37 came.
    The image is taken again (its first shot of
    `scripts/capture_screenshots.py`; the status bar shows this
    container's reference data). A template file that does not load
    still counts; the log names it.
  - `LoadScenarioWidget.cards` stays in file order: `select(0)` is still
    template 01, as its callers expect. `grid.cards` is the order shown.
  - Measured offscreen at 1600 x 900 on this machine, with other test
    runs on it: Home's first show 49-75 ms (43-55 ms before), a filter
    change 2-13 ms, a resize 12-17 ms. The first show was over the 50 ms
    of design rule 6 before this change; it is part of start-up (M3,
    "Home: template cards"). Headings whose lines wrap took 10-20 ms
    more in the same runs, so they are painted single lines.
- **Decision TC-4: the other lists.**
  - The command palette lists the templates in catalog order, each as
    "Open template > 22 starter first leo satellite (Getting started)".
    The category comes after the name, so the entry still starts with
    the number and the name, which is what a user types.
  - The Customize dialog shows one template and lists none; it does not
    change. No command of the command line lists the templates, so none
    changes (a new command is a change to the command line with its own
    records, and nobody asked for it).
  - The catalog in `scenarios/templates/README.md` has a heading per
    category, its line and a table of its templates, the numbers kept.
    A test reads it and compares it with `catalog.py`, as
    `tests/test_examples.py` reads `examples/README.md`. A generator
    would have to hold each template's long hand-written row too. The
    README's "A learning path" listed the templates in another order;
    the catalog takes its place.
  - The User Manual's "Which template next?" table lists the categories
    in order with their templates and what they teach; the same test
    checks it.
- **Decision TC-5: `spacemissionstudio/scenarios/` is a package now**
  (an `__init__.py`). `packages.find()` takes only folders with an
  `__init__.py`, so `catalog.py` was not in the wheel without it. A
  wheel built from this branch holds `catalog.py`, the `__init__.py`,
  the README and the 38 scenario files.
- **Decision TC-6: templates 38 to 42, added on `develop` while this
  branch was open, take these places.** 39 (orbit from a TLE or a state
  vector) and 42 (tabular atmosphere and lifetime) open "Orbits and
  orbit keeping": they are orbit-only and short. 40 (continuous low
  thrust) follows 03, after the impulsive station keepers. 41 (velocity
  pointing with navigation errors) follows 07: it is 07's spacecraft
  with one more feature. 38 (the budgets) follows 32 in "Spacecraft
  model, thermal and budgets": it fills the design 32 checks. The
  orbits description changes to name the new topics and stays one line
  under 90 characters. The Home category tests now take their counts
  and the attitude group from the catalog, so a new template needs no
  test change.

## Templates for every feature, batch B: templates 43 to 47 (2026-11-24)

The owner wants at least one template for every feature of the tool.
Batch A (templates 39 to 42) left eight gaps in
`docs/reference/template-coverage.md`. Batch B adds five templates for
the gaps a scenario file can show, and records why three cannot be a
template. No engine, schema or file-format change: the scenario stays at
schema version 8. The golden files of templates 01 to 42 are
byte-identical; each new template has its own, recorded with
`scripts/update_golden_outputs.py 43_ 44_ 45_ 46_ 47_ --write`. The work
ran without questions; each choice is below.

- **Decision TPL-B1: template 43, a 3D model from cylinders, spheres and
  an imported mesh.** A 150 kg microsatellite (template 22's orbit,
  full attitude, no control, 0.1 day): a cylinder bus with a sphere tank
  inside, a cylinder boom with a sphere magnetometer at its tip, and a
  camera imported from an `.obj` file. **The mesh file is synthetic**:
  the generator writes it (`_t43_camera_obj`), a closed 300 x 300 x
  400 mm box and an open square hood, in millimetres, with a first line
  that says it is synthetic and not a real product. It ships next to the
  template's folder, at `scenarios/meshes/43_synthetic_camera.obj`, and the model
  names it relative to the template, with its SHA-256, `units: mm` and
  `up_axis: z`. **Why a relative path:** the schema reads a mesh path as
  absolute or relative to the scenario file, and a template opens from
  its own folder; no schema change is needed. `pyproject.toml`'s package
  data now includes `scenarios/meshes/*.obj`, so a wheel has
  the file. **Why not in the templates' folder:**
  `tests/test_template_catalog.py` requires that it holds the scenarios
  and their README only (the loaders read every `.json` there), and
  `tests/gui/test_model_editor_window.py` that the 3D model editor never
  makes a `models` folder in it; the template names
  `../meshes/43_synthetic_camera.obj`, so both checks stay as they are. **Why the hood is a shell:** a funnel is open, and a solid
  part needs a closed surface; the box shows a solid mesh part. All
  masses are illustrative and add up to 150 kg. **Known limit:** Save
  As does not copy a model's mesh files, so the description says to give
  the file's full path, or import it again, after Save As in another
  folder (`BACKLOG.md`, Later; since SAF-3, Save As copies it). The Customize
  wizard reads the template's meshes from the templates' folder
  (`_set_model_part`); templates 28 and 32 to 34 have no mesh, so
  nothing changes for them.
- **Decision TPL-B2: template 44, the other five Monte Carlo
  dispersions.** Template 07's microsatellite on three wheels in
  Sun-safe pointing at 350 km, with drag and sunlight pressure, 0.03 day
  (half an orbit), 12 runs, batch seed 44, one process (about half a
  minute). Each run draws its initial attitude (any: Euler angles within
  +/- 180 deg), its body rate (0.2 deg/s 1-sigma added on each axis), its
  inertia (1 kg m^2 1-sigma on each diagonal, turned by 2 deg 1-sigma),
  its SRP coefficient (1.2 to 1.8) and the density scale (0.7 to 1.3).
  Every spread is illustrative. **Why this length and count:** the claims
  test stays near a minute, and every case still turns onto the Sun
  (within 5 minutes, measured on all 12). With 12 runs, chance gives rank
  correlations up to about 0.6; the description says so, and the
  density scale's correlation of 1 stands out. A project parameter
  (`monte_carlo.spread_statistic`) is in its "Try changing" (TPL-B6).
- **Decision TPL-B3: template 45, the 95th percentile over a run past 104
  days.** One 150 kg satellite at 400 km, 110 days from 1 January 2030,
  orbit only, NRLMSISE-00 at MSFC's 95th percentile (ESA AD10's
  operations case). **Why one template for two features:** a long run is
  where the solar activity matters, and the 110 days chain two segments
  (90 and 20). **Why J2 only and a 60 s step:** with degree 10 and the
  Sun and Moon a 120-day run took about 85 s here; with J2 alone the
  110 days take about 48 s. 60 s is `checks.long_step_s`, the longest
  step without a warning. **No
  synthetic space weather:** `CONTRIBUTING.md` asks for real data only,
  so the template uses the bundled CelesTrak file and NASA MSFC's
  prediction of November 2026; the 5th percentile and a local CelesTrak
  file are in its "Try changing". The F10.7 and Ap the description quotes
  are read from that bundled file (78.7 and 15.9 at the 95th, 70.6 and
  6.2 at the 5th, January 2030). Measured decay: 9.20 km (95th), 7.49 km
  (50th), 6.05 km (5th). The golden capture stops at 0.25 day, as for
  every template, so the chaining is checked by the claims test only.
- **Decision TPL-B4: template 46, assignment, if, while and a script
  block.** A 150 kg satellite at 400 km with an illustrative 20 mN,
  1500 s thruster (`constant_thrust`, VNB). Assignments switch it off and
  on (`raise-sat.constant_thrust.thrust_n`), a `while` propagates 0.05 day
  at a time while the altitude is below 420 km (21 times), an `if` takes
  a snapshot when the altitude is reached, and a script block adds the
  semi-major axis and the period from vis-viva to Results › Output.
  **Why two-body gravity and no drag:** the conditions read the
  osculating altitude; with J2 it swings by several kilometres in an
  orbit and the snapshots looked inconsistent. **The script block:** it
  runs only with the user's consent, as every script block
  (SRS-S-03); the description says to read its code first. The golden
  capture now runs a template's script block (`tests/golden_capture.py`,
  `allow_scripts=True`): the templates are the app's own, and no
  template before 46 has a script block, so no existing comparison
  changes.
- **Decision TPL-B5: template 47, sensor faults.** Two microsatellites
  side by side in Sun-safe pointing from the true Sun direction, each
  with a sun sensor on +z and one on -z, a magnetometer and a thermal
  sensor (template 20's), for 0.04 day in March 2027 (inside WMM2025).
  faulty-sat has three fault modes: css-2 `stuck_max`, the magnetometer's
  z axis `spiking` (probability 0.01, amount 3) and the thermal sensor's
  reading `stuck_value` at 20 C. **Why the flight software reads the
  true state:** while building the template we found that the Sun
  heading estimated from sun sensors (`fsw.build_css_sun_estimation`)
  uses its own copies of the sensors with their direction, field of view
  and noise but not their faults, and the torque rods' momentum
  management has its own magnetometer. A fault therefore changes the
  reading only. The description says so; `BACKLOG.md` has an item to
  decide whether faults should reach the flight software. **Why not
  `stuck_current` on a sun sensor:** at the start it holds 0 (the value
  before the first update), which looks like `off`. The spikes come from
  the standard library's random numbers, so the claims test checks them
  with bounds, and the golden comparison treats `sensor.` series as noise
  on another library, as before.
- **Decision TPL-B6: three features stay without a template.** A
  template is a scenario file that opens from the app's folder and is
  saved elsewhere or customized.
  - **An IDM-CIC import** reads a model file of another format into a
    scenario; the template would be its result, not the import. Shipping
    an import file would mean writing a file in that format. The
    importer's synthetic test fixtures (`tests/idm_fixtures.py`) and the
    how-to page show it.
  - **Plugins** are Python packages installed next to the app; a
    scenario cannot carry one. `docs/user-manual/plugins.md` has a
    complete example that `tests/test_plugins.py` runs.
  - **A project configuration** is a file named relative to the
    scenario's folder. Save As and Customize would leave it behind, and
    a scenario whose configuration cannot be read does not validate, so
    the template would fail in the two ways templates are used. Template
    44's "Try changing" sets one parameter after Save As.
- **Decision TPL-B7: the records.** Each template has a description, a
  claims test (`tests/test_template_claims.py`; 44 and 45 are marked
  slow), a golden file, its two hashes in `tests/data/scenario_hashes.json`,
  a Customize wizard, a catalog entry and a row in the templates' README,
  and its rows in the coverage page. Tests that pin the number of
  templates changed only that number (`docs/ui/TEST_CHANGES.md`).
  **The catalog** (`scenarios/catalog.py`, decision TC-1): 43 after 28
  in "Spacecraft model, thermal and budgets" (a model from more shapes,
  before the mounted equipment of 32); 44 last in "Uncertainty (Monte
  Carlo)"; 45 after 42 in "Orbits and orbit keeping" (drag again, then
  the solar activity over a long run); 46 after 16 in "Maneuvers and
  Mission Sequence"; 47 after 14 in "Attitude and control" (sun sensors,
  then their faults). Two category lines name the new topics: "Orbit
  inputs, drag and solar activity, station keeping, low thrust,
  formations." and "Burns, transfers and control flow as a list of
  commands in time order." (each one line, at most 90 characters).

## Documentation in Simplified Technical English, group 1: the first-contact documents (2026-11-25)

The owner's request: the root README was "absolutely horrendous for new
users, too much prose and thus too much noise"; all documentation is to
be updated and improved with ASD-STE100 Simplified Technical English.
This first group is the documents a new user reads first, the writing
standard and its check. Groups 2 to 6 are in `BACKLOG.md`.

- **Decision DOC-1: a short standard and a check that reads it.**
  `docs/developer/writing-style.md` summarises the public STE principles
  in our own words (not the specification's text): procedure sentences
  at most 20 words, descriptions at most 25, paragraphs at most six
  sentences, one instruction a sentence, imperative, active, present,
  one name for one thing. Its term list is taken from the code (the
  navigation rail, the menu bar, the commands of the action registry,
  the area pages, the window titles). `scripts/check_writing.py` reads
  the standard's "Words not to use" table, so the list has one source.
  **How the check decides:** a sentence in a numbered list, or one that
  starts with an imperative verb, is a procedure; a semicolon ends a
  sentence for the length (a list fragment) but not for the paragraph
  count; code, tables (for the length), headings, HTML, block quotes,
  link-only lines and the text between `<!-- check-writing: off -->` and
  `<!-- check-writing: on -->` are not checked; the root README is
  checked down to "# Original Basilisk README". `tests/test_writing_style.py`
  holds the list of checked documents (`GROUP_1`); a later group adds
  its own. **Why:** a rule a script can test stays true after the next
  edit; a heuristic that a writer can see beats a parser that guesses.
  The append-only records (CHANGELOG, HISTORY, DECISIONS, BACKLOG,
  TEST_CHANGES, `packaging/VERIFICATION_HISTORY.md`), the release notes
  and generated documents keep their form.
- **Decision DOC-2: paths with "›".** The documents write a path in the
  app as the app does (decision B12-1): **Results › Plots**, never ">".
  The check reports " > " outside code. Quoted messages keep their text.
- **Decision DOC-3: the root README is a front door of 100 lines.**
  Banner, badges, three sentences and the screenshot; an install table
  (the `.deb`, the setup program, one `pip` line from source, checked
  with `pip install --dry-run` on Python 3.14); three steps with
  template 22; a table of what the app does, each row linked to its
  how-to; where to go next; what the fork adds; status and licence. The
  version history (about 90 lines) is in the CHANGELOG, and the README
  links to it. **The legal statements keep their meaning**, each as its
  own line: the licence (EUPL-1.2 from the release after 2.6.0, ISC
  before), Basilisk's ISC licence and copyright holders, the
  THIRD_PARTY_NOTICES, the AI authorship, no copyright claimed, the
  independence (not affiliated, not endorsed) and no warranty (EUPL
  Articles 7 and 8). **The release-record lines stay:** the version
  badge, "**Version:**" and "**Platforms:**" (`docs/developer/releasing.md`
  section 3; no test or tool reads them). The Basilisk part is byte for
  byte as before.
- **Decision DOC-4: one getting-started guide.** `docs/getting-started.md`
  is the source; `GETTING_STARTED.md` is a three-line pointer (its table
  of sections is gone). The guide keeps its nine numbered sections and
  their anchors, because the SUM (`compliance/docs/SUM.md`) cites "GS
  sections 3 to 9" and other pages link the anchors.
- **Decision DOC-5: the template catalog says one line per template.**
  The README is written by hand (no generator; the descriptions of
  `scripts/_template_descriptions.py` go into the template files). The
  "Teaches" cells were up to 1765 characters; each is now one sentence.
  The details are in each template's description (shown on its Home card
  and on **Scenario › General**), and `tests/test_template_claims.py`
  checks the claimed values. The catalog structure that
  `tests/test_template_catalog.py` checks is unchanged.
- **Decision DOC-6: the packaging records move to a record file.** The
  verification records by hand (1.0.0, 1.1.0, the venv-based `.deb`, the
  first bundled builds, the two `build_wheel.sh` bugs, the note on the
  unrun PowerShell scripts) moved to `packaging/VERIFICATION_HISTORY.md`
  in their own words (only list indents removed and one opening phrase
  joined). `packaging/README.md` says what
  is true now: the files, the offline policy, the release files (eleven),
  the `.deb`, the setup program, the scripts, the bundled Python, the
  hashes, and what is not done.
- **Decision DOC-7: the screenshot stays.** `docs/images/scenario_editor_tab.png`
  (2026-11-19) shows the current window: menu bar, top bar, rail, tree.
  `scripts/capture_ui_screens.py` does not make it
  (`scripts/capture_screenshots.py` does), so it is kept.
- **Decision DOC-8: a slot for the feature-access page.** The
  documentation index has an HTML comment where the row of
  `docs/reference/feature-access.md` goes, because that page is not on
  `develop` yet and a link to it would not resolve.
- **Decision DOC-9: stale facts corrected.** 41 and 32 templates (47 in
  nine categories); `validate` prints schema version 8, not 6; Home's
  button is **Open template**, not **Open**; **Check Reference Data** is
  in the **Tools** menu and the **Run** area; the status bar shows
  Basilisk only when it needs attention (**View › Status Bar: All
  Details** shows it always); the reference data window shows
  **Present**, not `ok`; **Export Orbits as CCSDS...** is in the **File**
  menu; the API list of the examples; the lifetime sweep prints 2.66 and
  6.84 years (2.65 and 6.83 before, a last-digit change); two
  troubleshooting rows about files of 1.x and 2.2.0 became one general
  row. The FAQ's last heading says "show", not "print" (no page linked
  its anchor).
- **Found, not changed (no code change in this work):** the Exports page
  (`gui/exports_page.py`) gives **Export Orbits as CCSDS...** under
  "Tools ›", but the menu bar has it under **File**; the support data
  message (`engine/kernels.py`) says "Reference data dialog (Settings >
  Reference data, ...)", with ">" and "dialog". `BACKLOG.md`, "Later",
  has an item.

## Feature access: no feature hidden (2026-11-24)

The owner: "Make sure that no feature is hidden and that the users can
actually use them." An audit of every feature, with what was hidden made
reachable and the rest in the backlog. No engine, schema or file-format
change; the golden files are byte-identical.

- **Decision FA-1: one page is the record, and the tests read it.**
  `docs/reference/feature-access.md` has a table per area (feature, the
  path in the app with its command id and keys, the manual section, the
  test that follows the path, the status) and one for the command line
  (each command with every flag). `tests/test_feature_access.py` fails
  when a command or flag has no row, a link or a named test is missing,
  or the summary's counts are wrong; `tests/gui/test_feature_access_gui.py`
  fails when a command of the window has no row or the row gives other
  keys than the command has. A new feature so needs its place on the
  page. The platform's own keys (New, Open, Save, Save As, Quit, Undo,
  Redo, the manual) differ between systems: the page may leave them out.
- **Decision FA-2: the pointing budget's commands.** The six actions of
  Budgets › Pointing are window commands in a Tools › Pointing Budget submenu (Tools ›
  Budgets keeps its three equipment commands) and in the
  palette. Each shows the Pointing page first (the Budgets area fills a
  page only when it is shown, so the page's own action could act on an
  old copy) and then does the page's action; when it cannot act (no
  spacecraft, no pointing budget yet, one already there) a note says
  why. Keys for the two frequent ones: Add Pointing Requirement
  `Ctrl+Shift+E` and Add Pointing Contributor `Ctrl+Shift+T`. Both were
  free in the window and in the JSON page. `Ctrl+Alt` was not used: it is
  AltGr on many European keyboards. `Ctrl+Shift+P` was not used either:
  other tools open their palette with it. The page's buttons show the
  keys in their tooltips.
- **Decision FA-3: the Spacecraft and Ground stations buttons as
  commands.** Add Spacecraft, New Spacecraft from Template..., the three
  generators and Add Ground Station are in a new Tools › Scenario submenu
  and in the palette. Each shows its page and clicks the page's button,
  so it does what the button does, with its rules; a button that is off
  gives its reason as a note.
- **Decision FA-4: the run's exports in the File menu.** The
  reproduction bundle and the CCSDS OEM were only in the menu of Results ›
  Plots › Export all..., which is off until a plot is ticked. They are
  now also File › Export Ephemeris as CCSDS OEM... and File › Export
  Reproduction Bundle..., after Export Orbits as CCSDS..., on while a run
  is shown and no export goes. Export Orbits as CCSDS... stays where it
  was. The button's own menu items keep their names (a test and the
  Exports page name them).
- **Decision FA-5: every export in the palette.** The palette lists each
  row of Reports › Exports as "Export › (name)" and opens the view that
  makes it, as a double-click on the row does. It does not write the file
  itself: most exports need a choice on their view first. Two exports
  with one name carry their format: "Plot image (PNG)".
- **Decision FA-6: the run views' empty states lead to their action.**
  Before a run, Results › Plots, 3D View, the map, Timeline, Compare and
  Dashboard have a Run button; Output has Go to Mission Sequence (a
  Report step fills it); Dashboard also Open Template 19 (a Comms
  pointing spacecraft). The Run buttons are secondary (the top bar's Run
  is the one accent) and follow Run: off, with its reason, when a run
  cannot start. Budgets' "No spacecraft" keeps its text without a button:
  its one button is the page's own Add.
- **Decision FA-7: what counts as a form field, and as CLI only.** A
  scenario field has a form field when the GUI code names it (as a
  string or an attribute); the few it never names are listed with their
  reason in the page and in the test. The test is a heuristic: a field
  with a common name may pass without a form field of its own; the
  round trip of every template through the forms
  (`tests/gui/test_forms.py`) covers the rest. A command-line command is
  "CLI only" when it serves scripts or a check before a batch job and
  the app has the result another way: `link-budget` (one geometry, while
  the app shows the run's own) and `spaceweather-resolve` (the run's
  provenance names the file used).
- **Decision FA-8: the test guard against blocking dialogs covers
  QInputDialog.** Its getters run their own event loop, as a message box
  does, and the guard of `tests/gui/conftest.py` did not replace them:
  3D Model... with two spacecraft hung a test of this work instead of
  failing. The guard now replaces `getItem`, `getText`,
  `getMultiLineText`, `getInt` and `getDouble` as it replaces the others.
  No existing test opened one unreplaced.
- **Decision FA-9: the run comparison as JSON goes to the backlog.** The
  command line's `compare --out` has no counterpart in Results › Compare.
  The button is small work, but its row in Reports › Exports (every
  export is listed there) changes the count that
  `tests/gui/test_reports_and_settings.py::test_every_export_is_listed_never_written_at_first`
  checks (23), and a GUI test may change only how it reaches a widget.
  The owner decides.
- **Decision FA-10: a palette row is as wide as the list.** The
  template entries now carry their category ("Open template › 19 sun
  pointing comms link (Power, communications and data)"): the longest
  rows were wider than the palette, the list scrolled sideways, and the
  keys at the right end of a row (`Ctrl+Shift+E`) were cut. A row now
  takes the list's width, its name elided before the keys, as the
  palette already drew it; the list never scrolls sideways.

## Documentation in Simplified Technical English, group 4: the model pages (2026-11-29)

The owner's request (group 1): all documentation updated, nothing stale,
and improved with ASD-STE100 Simplified Technical English. Group 4 is the
21 pages of `docs/models/`, rewritten by `docs/developer/writing-style.md`
(decision DOC-1).

- **Decision DOC-10: the model pages only; the reference pages wait.**
  The backlog item named `docs/models/`, `docs/reference/` and
  `docs/api.md`. The feature-access work edited `docs/reference/` at the
  same time, so this group took `docs/models/` alone. The reference pages
  and `docs/api.md` stay in `BACKLOG.md` as their own item. The 21 pages
  are `GROUP_4` in `tests/test_writing_style.py`.
- **Decision DOC-11: the math stays as it is.** Every equation, symbol,
  unit, number, assumption, validity range and source citation is
  unchanged. The rules of the standard apply to the prose around them.
  Code blocks and tables are not reflowed, except where a cell named a
  place in the window that has moved (the **End of Life** tab, the
  **Scenario** area). A script compared the numbers, code spans, code
  lines, table rows and citations of each page before and after; the only
  ones missing are the history of DOC-12 and the cells of DOC-14.
- **Decision DOC-12: history leaves the model pages.** The standard says
  a user document tells what is true now. Three passages told what
  changed and when:
  - `constants.md`, "What was unified (2026-10-30)", a table of the
    values before the one set, and "It used a fixed 37 until 2026-10-30";
  - `lifetime.md`, "before 2.0.0 a 600 km orbit at the critical
    inclination was reported to re-enter at once" and "Until 2026-10-30
    the estimate raised an error instead";
  - `flight-software-and-navigation.md`, "The editor labelled it `[-]`
    before".

  `docs/changes.md` holds each of these with its before and after values
  ("one set of physical constants" and "the rest of the one set", both
  2026-10-30; "the lifetime's traces; a decay reaching the ground within a
  step"), and `constants.md` points to it. A rationale that needs the old
  value keeps it: the 1e-10 tolerance (`dynamics-run-control.md`) still
  says what Basilisk's 1e-4 gave and which templates changed, because that
  is why the value is what it is.
- **Decision DOC-13: a list of sources is a table.** The 19 sources of
  `materials.md` were a numbered list; the check reads a numbered item as
  a step (20 words). Each source is a citation of 21 to 30 words that must
  stay exact, so the list became a table ("No." and "Source"), with the
  same numbers and text. A script compared every value and source of the
  page with `config/materials.py`: 0 differences.
- **Decision DOC-14: stale facts corrected** (each against the code):
  - **ITU-R P.676-13 Part 1:** the page said the installers download it.
    They do not include it (the ITU allows a copy only with written
    permission, `docs/legal/DATA_TERMS.md` D1). The page now gives the three
    ways: `gaseous-attenuation --fetch`, `--import`, and the **Reference
    data** window (**Download...**, **Gaseous attenuation (ITU-R P.676-13,
    data file Part 1)**, or **Import file...**). It also said "Reference
    data > Download", with ">".
  - **The lifetime's density:** the page named NRLMSISE-00 and the
    exponential model only. `engine/lifetime.py` also takes the tabular
    model, with the warning `lifetime.tabular_atmosphere`.
  - **The propellant budget's place:** "the Budget page" is
    **Budgets › Propellant** (it moved from Run › Budget); its inputs are
    **Scenario › Spacecraft › Budget (AD10)**.
  - **Where Show calculation is** (the index): **Budgets › Propellant**,
    **Run › End of Life**, **Results › Dashboard** (the link and the
    **Power** card), the **Timeline**, and a card of **Results ›
    Overview**. The index also lists the data totals and the power at the
    time cursor, which have traces too.
  - **The atmosphere tables' files:** "fetched once at installation" is
    now "the installers include them; a source installation downloads
    them with `kernels-status`".
  - **The mean elements' trace:** not an **Open** button on the Overview
    card. Click the card, then **Open** beside its source in the
    **Calculation** panel.
  - **Names of the window:** the "reference-data panel" is the
    **Reference data** window with **Out of date**; "the editor" is the
    **Scenario** area; `Record every` is **Record every [s]**
    (`sim_settings.record_interval_s`); Abort is **Cancel Run**; the
    mission sequence editor is the **Mission sequence** page; "the app's
    **to check**" is the count on the **Overview** page ("Overview (1 to
    check)"); **Generate Walker constellation...** and **New from
    template...** also have their **Tools › Scenario** items of develop's
    menu bar; the gain `c_gain` shows as **Control gain [1/s]**.
  - **The index's "Not yet covered":** it reported a check of 2026-10-30.
    Now it says that every area of parameters has its page, which
    `tests/test_config.py` checks.
  - **`materials.md`, "Generated from the code":** no generator writes the
    page. It now says that `config/materials.py` is the reference and that
    `tests/test_thermal_library.py` checks the table.
  - **Smaller additions:** the index's row for the dynamics page names
    the shadows (`dynamics.shadowing_bodies`), which that page covers; the
    integrators' schema names and the default (`rkf78`); `engine/shadows.py`, `engine/atmosphere_tables.py`,
    `engine/gaseous_attenuation.py` and `engine/solar_degradation.py` in
    the code lists.
- **Decision DOC-15: the anchors stay.** Every heading that a document,
  the in-app Help or the code links to keeps its text, so its anchor stays
  (for example `#the-atmospheric-gases-atmospheric_loss`,
  `#solar-array-degradation-degradation`, `#how-each-event-was-found`,
  `#the-activity-timeline`, `#fixed-rules-and-why`). Three headings
  changed, none linked from anywhere: "What was unified (2026-10-30)"
  (removed, DOC-12), "The mission sequence's numerical settings" and "In
  the editor". The index gained "How a number was computed". The text
  that tests read stays: each parameter's short name in code
  (`tests/test_config.py`), each model's name and title
  (`tests/test_model_registry.py`), the materials table's rows
  (`tests/test_thermal_library.py`), and "Estimated", which
  `engine/propellant_budget.py` cites.
- **Found, not changed (no code change in this work):** three texts that
  the window shows say "spacecraft editor": the status line of
  **Budgets › Propellant** (`gui/budget_widget.py`), a tooltip of the
  phasing formation dialog (`gui/phasing_formation_dialog.py`) and the
  rule `import.power_defaults` (`engine/findings.py`). The term list
  calls it the **Scenario** area. `BACKLOG.md`, "Later", has an item.

## Documentation in Simplified Technical English, group 2: the how-to guides (2026-11-29)

The 28 pages of `docs/user-manual/` are rewritten by the writing standard
(decision DOC-1) and added to `CHECKED` as `GROUP_2` in
`tests/test_writing_style.py`. Group 1 is decisions DOC-1 to DOC-9, group 4
DOC-10 to DOC-15.

- **Decision DOC-16: one form for a how-to page.** A title, one line
  that says what the page is for, a "Before you start" line where the
  task needs something first, then numbered steps: one action a step,
  imperative, 20 words at most, and "You should see ..." after the steps
  whose result matters. Options, fields, files and outcomes are short
  tables, not paragraphs. A page links to the User Manual or the model
  page for the method instead of explaining it again (the Monte Carlo
  page now points to the command-line page for the options of
  `monte-carlo`). **Why:** the owner asked for less prose; a step list
  is checkable against the window, one step at a time. The pages are
  about 15 % longer in words: STE keeps the articles, a long sentence
  becomes two, and a list of options becomes a table with a header.
- **Decision DOC-17: the window's labels, with the code beside them.**
  The pages name what the window shows: the FSW modes by their labels
  (**Target pointing**, with `locationPointing` in code), the bodies as
  the lists show them (**Sun**, **Moon**, **Mars barycentre**,
  **433 Eros**), each field with its unit as its form row writes it
  (**Duration [days]**, **Minimum elevation mask [deg]**). The code
  names stay where a user types them (the JSON page, a configuration
  file, the command line).
- **Decision DOC-18: every anchor stays.** Each heading that a link
  points to (from the repository, `spacemissionstudio/help/`, the
  compliance documents, the code and the CHANGELOG) keeps its text:
  `#reproduce-a-result`, `#3d-models`, `#in-the-app`, `#work-offline`,
  `#choose-a-model`, `#power-panel-and-battery`, `#build-a-constellation`,
  the four of the operations page, the four of the IDM-CIC page, the two
  of the thermal page, the three of the model analyses page and
  `#equipment-stowed-configuration-materials-and-the-analyses`. One
  heading that no link used is renamed ("Set up a batch" is "Prepare a
  batch": "set up" is on the list of words not to use). Every relative
  link and anchor of the SpaceMissionStudio Markdown files resolves (a
  script with GitHub's heading slugs). `scripts/sync_help.py` copies only
  `USER_MANUAL.md` and its images, so it was not run.
- **Decision DOC-19: printed output is what the commands print now.**
  `validate` prints schema version 8; the lifetime of template 22 with
  the bundled space weather is 2047-04-08 (it was 2047-04-07); the
  example of `model` is template 28's real output, not an output for a
  file that does not exist; the first lines of `assumptions` are the
  real ones. The blocks that tests read are byte for byte as before: the
  `budgets` and `pointing` examples and the `budgets` output of
  `budgets.md`, the plugin and the `plugins` output of `plugins.md`.
- **Decision DOC-20: stale facts corrected.** Each is in the HISTORY
  entry of this work. The main ones: "✓ valid" at the bottom of the
  Scenario area (the status bar's problem count says **No problems**);
  **File › New from template** (no such item: Home or the palette);
  **Ctrl+K** for the CCSDS export and check (they are **File › Export
  Orbits as CCSDS...** and **Tools › Check a CCSDS File...**); the run's
  OEM and bundle are also in the **File** menu; "the Power tab" of the
  spacecraft (the group **Equipment list and power modes** on
  **Power / propulsion / link budget**); "Spacecraft › Edit › 3D model"
  and "Spacecraft › Solar arrays"; "File › New, Open"; the reference
  data statuses (**Present**, **Missing**, **Out of date**, **Not
  downloaded**); the ITU-R P.676-13 file "installed with the tool" (it
  is downloaded on request); the lifetime sweep's 2.65 years (2.66); the
  3D model editor's "Analyses" (it has no such tab); the exit status 5
  of a Monte Carlo requirement, missing from the exit-code table; the
  `thermal` options `--sweep`, `--sensitivity`, `--relative` and
  `--monte-carlo`, missing from the command-line page.
- **Decision DOC-21: two pages outside the group corrected where they
  were wrong.** `docs/reference/feature-access.md` gave the station
  keeping, optical navigation and landmark navigation groups on **Orbit
  / mass** and **Attitude control**; they are on **Power / propulsion /
  link budget**. Its "Customize..." is **Customize and open...** and its
  "Import..." is **Import CCSDS OPM/OMM...**. The term list of
  `docs/developer/writing-style.md` gains the **File** menu's two run
  exports, **Tools › Scenario** and **Tools › Pointing Budget**, and the
  pages **Sensors / actuators** and **Attitude control**. Only the
  facts changed; the rewrite of those pages is in later groups.
- **Decision DOC-22: no release history in a how-to.** "Until 2.10.0 it
  was Run › Budget" and "They were the Save SVG... buttons" are gone (the
  CHANGELOG has them). What a user must know stays: a scenario with a
  `budgets` section needs 2.11.0 or later, a version 2 section 2.16.0 or
  later, and a Monte Carlo batch of 2.13.1 or earlier has no data file
  record.
- **Found, not changed (no code change in this work):** besides the two
  texts of DOC-9, these texts of the app name a place differently from
  the window. `gui/exports_page.py` gives "Scenario › 3D Model... ›
  Export .obj..." (the Scenario area's button is **3D Model**; the menu
  item is **Tools › 3D Model...**), and so do a tooltip of
  `gui/reentry_section.py` and a note of `gui/design_checks_widget.py` and "Run › End of Life › Re-entry
  casualty › Save..." (the group is **Re-entry casualty
  (preliminary)**). The tooltip of **Check Reference Data**
  (`gui/main_window.py`) says "the Reference data dialog's Download...
  menu" (the window is the **Reference data** window). Two placeholders
  use "e.g.": "Filter settings, e.g. 'correction'" (the Customize dialog)
  and "Field contains, e.g. dry_mass_kg" (the change history window).
  `BACKLOG.md`, "Later", has them with the item of DOC-9.

## The command line's features in the app (2026-11-29)

The owner wants no feature hidden: everything usable from the GUI. Four
commands had no path in the app: `compare --out` (backlog, FA-9),
`reproduce` (backlog), `link-budget` and `spaceweather-resolve` (CLI
only, FA-7). Each now has one, with the command line's own code and
numbers. No schema or file-format change; the golden files are
byte-identical.

- **Decision FA-11: the run comparison as JSON, from Results › Compare.**
  `engine.run_comparison.json_text` writes the file; `compare --out` and
  the app call it, so the bytes are the same. **Export JSON...** sits at
  the right of Compare's status line. It is on with exactly two runs
  ticked: the file compares a pair, the older is `a` and the names are
  "run 2", as the command line writes them. It computes and writes in a
  worker thread, and a toast says where. **File › Export Run
  Comparison...** shows Compare and does the same (Compare fills itself
  only when shown, as FA-2's commands show their page first). Reports ›
  Exports has its row, "Run comparison", which opens Compare, as every
  row opens its view (FA-5). FA-9's count change of
  `test_every_export_is_listed_never_written_at_first` (23 to 24) needs
  the new name in that test's set of names too: the set lists every row.
  `docs/ui/TEST_CHANGES.md` has both.
- **Decision FA-12: the space-weather file under the space-weather
  fields.** Scenario › Environment's Atmosphere and drag group ends with
  a value sheet: the file the run reads with its first and last day, the
  data file with its days, and the MSFC prediction when the run needs
  one; the resolver's notes as a note list, a resolve error as a warning.
  It is `engine.spaceweather.resolve_for` for the epoch and the duration,
  the call of `spaceweather-resolve`. The resolver reads the data file and
  can write the CSV into the cache, so it runs in a worker, 250 ms after
  the last change of the source, a file, the solar activity, the
  duration, the epoch, a spacecraft's drag or the configuration, and only
  while the page is shown. An atmosphere that reads no space weather says
  so instead; with no spacecraft with drag a note says the run reads the
  file only with drag. The cache's file names run to 80 characters: the
  sheet cuts them in the middle at 280 px (the tooltip has the path), so
  the form does not grow wider than the page. **Tools › Space-Weather
  File of the Run** opens the page at the sheet.
- **Decision FA-13: the link budget at a geometry in a window of its
  own.** The budget needs no run, so it is not a Dashboard card (the
  Dashboard shows only after a Comms pointing run), and the area tab
  lists are fixed by tests (`test_workspace.py`, `test_budgets_area.py`).
  **Tools › Link Budget at a Geometry...** opens a window, not modal, as
  Change History is; the Dashboard's RF link card has **What if...**
  beside Show calculation, which opens it at the time cursor's range,
  elevation and pointing error (rounded to the fields' steps, 0.1 km and
  0.01 deg). The CLI's geometry code moved to
  `engine.link_budget.budget_at_geometry`; `link-budget` prints the same
  text and returns the same exit codes. The window's traces name its
  fields as their source ("option: Link Budget at a Geometry, Range")
  where the command line names its options. **Show calculation** gives
  the margin first, as the Dashboard does, then every trace in the order
  `--explain` prints. The budget is a few equations: it is computed on
  the GUI thread 250 ms after the last edit, as the Dashboard computes
  its own. `--out` stays for scripts: a Save... would be one more Exports
  row and one more change of FA-9's count.
- **Decision FA-14: Reproduce a Bundle... in the Reports header and the
  File menu.** It checks the bundle (`reproduction.read_manifest`,
  `bundled_scenario`) in a worker, asks before the scenario's script
  blocks run (Run's dialog, which says that the bundle's scripts run),
  then runs `reproduction.reproduce` in a second worker, with the
  progress strip and **Cancel Run** (`Esc`), one job at a time with Run.
  `reproduce` got keyword-only hooks (`on_progress`, `should_cancel`,
  `on_step`): with them the run goes in chunks, as the app's Run
  (`run_live`, or the Mission Sequence's checks), so Cancel stops it at
  the next chunk; without them it runs in one piece, as before. A bundle
  reproduced both ways gave the same lines (largest difference 0 of
  scale). `Reproduction` also holds the new run's scenario and result,
  outside its lines. The new run goes to a temporary folder
  (`temp_folders.REPRODUCTION`), is kept in Run › History with the mode
  "Reproduction", and the folder is deleted. Results › Compare then lists
  the bundle's run, read back from its CSV files, before the session's
  runs (number 0, so no saved run has it; it cannot be deleted from
  there), ticks it with the new run, and shows the report above the
  tables: the verdict as a status, the other lines `reproduce` prints as
  notes (a differing series and the DIFFERS: lines as warnings). The
  tolerance is the command line's default, 1e-6; `--rtol` and
  `--out-dir` are for scripts. The window does not close while a
  reproduction runs, as for a run.
- **Decision FA-15: a command without a path in the app fails a test.**
  `tests/test_feature_access.py` now checks that each command's row names
  where the app does the same; a row with "none" must be in the backlog
  with its reason, and a "CLI only" row needs its command on the test's
  `_CLI_ONLY` list, with the reason. The list is empty: the owner asked
  for every feature in the app, and the four rows changed to OK, as he
  asked, not to Fixed.
- **Decision FA-16: no new keys.** None of the four is a frequent action
  (a comparison file, a bundle, a what-if, a check before a run): each is
  in its menu and the command palette, without a shortcut.

## The operations form: Scenario › Operations (2026-11-29)

The feature-access audit's last gap: the scenario's operations section
was edited only in Scenario › JSON. It now has a form. No engine,
record, check or file-format change; the golden files are byte-identical.
The numbers start at FA-17: FA-11 to FA-16 are those of the command
line's features in the app (merged first).

- **Decision FA-17: the schema's help for the operations records.** The
  form's tooltips take the field's description from the schema, as the
  JSON page's hover does. `scripts/build_field_help.py` now reads
  `schema/operations.py` too, and `schema/fields.py` lists the
  section's lists, fixed choices and name references. This adds help
  text only: no record, field, default, check or file format changes.
  The JSON page so completes and explains the fields inside the
  operations lists too, and `tests/test_feature_access.py` now walks
  every operations record and holds each field to the form.
- **Decision FA-18: the Operations node shows while the scenario has the
  section.** The section is optional, and most scenarios have none. A
  scenario without it gets one from Add Operations Section: Tools ›
  Scenario, the palette, and Run › Plan's empty state (beside Open
  Template 35). The new section plans every spacecraft over one day from
  the epoch; it invents no mission value (O-07). An always-shown node
  with an empty state was the alternative; it changes the tree that
  `tests/gui/test_workspace.py::test_the_areas_and_what_they_hold` pins
  for a scenario without the section, and a GUI test may change only how
  it reaches a widget. Remove Operations Section (on the Operations page)
  needs no confirmation: Undo brings the section back, as with Remove of
  a ground station.
- **Decision FA-19: a page per part, the whole section.** The backlog
  named five parts; the form has all of them, so no field of the section
  is left to the JSON page: the Operations page (horizon, geometry),
  Activity types, Targets, Requests, Station planning, Spacecraft
  planning, Scheduler, What-if events and Verification. A list page is a
  table (Add, Duplicate, Remove) with the form of the row picked under
  it, as the device lists are. Station and spacecraft settings are named
  by their station or spacecraft: Add and Duplicate take the next one
  without settings, and are off with the reason when there is none. The
  locks stay on Run › Plan (a plan product); the Operations page says
  how many there are. The section's `version` has no field: there is one
  version.
- **Decision FA-20: only what the user changes is written.** A form
  reads back a value only when it differs from the record's (20 stays
  20.0, a weight left at its default is not added), so an untouched
  section saves byte for byte. A field shows only for the kinds that use
  it. A hidden field is cleared only where the validation needs it (a
  contact's duration, a maneuver's impulse, a what-if event's fields of
  another kind); the others keep their value. A number that can be
  missing has a tick box: always for an optional one, and for a required
  one while it has no value, so a new target never shows a latitude of 0
  that it does not hold.
- **Decision FA-21: a new name follows.** Renaming an activity type
  renames it in the targets, requests, locks and the spacecraft's
  contact activity; renaming a target or a request renames it in the
  what-if events and the locks. A renamed spacecraft or ground station
  already followed (`schema.operations.rename`).
- **Decision FA-22: four commands to add an item.** Add Activity Type,
  Add Target, Add Request and Add What-if Event, with Add Operations
  Section, are in Tools › Scenario and the palette. Each shows its page
  and clicks its Add (FA-3). No keys (FA-16): none is a frequent action.
  Each is off, with the reason, while the scenario has no section (Add
  Operations Section while it has one).
- **Decision FA-23: Import targets.** `operations.targets.read` read
  targets from a CSV or GeoJSON file, but no command or page used it.
  Targets › Import... now does, in a worker. The targets come after the
  others with their own names; a repeated name is a problem in Problems,
  as it would be in the file.
- **Decision FA-24: an edit applies after 300 ms, and text that cannot
  be read is not applied.** As on a spacecraft's page, an edit is
  applied once typing pauses. A line of a mask or a window list that is
  not two values is held as the form's error (Problems lists it and the
  scenario cannot be saved or run) and the section keeps its value. A
  value that reads but breaks a rule (a duration of 0 s) is applied, and
  the scenario's validation says why, at the field.

## A strict test of every scenario field (2026-11-30)

The owner asked whether every feature that was hidden is now usable and
editable in the scenario creator. The test of FA-7 only found each
field's name in the GUI code. `tests/gui/test_field_editability.py`
now changes each field through its widget and reads the scenario back.

- **Decision FA-25: a field passes when a user can change it.** A page
  of the test opens a template in the form that edits it, sets a new
  value through each widget as a user does (a spin box, a text, each
  item of a choice, a tick, a table cell through its delegate's editor,
  Add and Remove), reads the scenario as Save does, and keeps what
  changed (`tests/field_probe.py`). A value must take the value set, in
  the unit the form shows; a choice must offer each allowed value; a list
  of records must take Add and Remove; an optional record must be added
  or removed by its tick. A field that always holds a record passes
  through that record's fields. The JSON page does not count. A template
  that lacks what a field needs gets it from a small change in the test
  (a third spacecraft for a chief to pick, a gain table, a lock), not
  from a new template. Each field is claimed by one page, or is on
  `NOT_IN_A_FORM` with its reason; the page
  `docs/reference/feature-access.md` gives the same list. Before the
  fixes below, 480 of the 653 fields that are no record passed; now 567
  do, and 86 have their reason.
- **Decision FA-26: an edit no field shows is still an edit.** A
  spacecraft's page applies its edits when one of its fields changes. A
  tick of an optional group, a table row removed, a cell of the thermal
  model's tables and Remove the model changed nothing the page watched,
  so the edit was applied only with the next other one, or lost.
  `page_tree.watch_edits` now also follows a checkable group's tick, a
  table widget's removed rows and the cells and rows of a table of its
  own model; Remove the model sends `model_edited`.
- **Decision FA-27: small fixes the test found, the rest to the
  backlog.** Unticking a part's Shown in the 3D model editor crashed the
  app: the list was built again inside the box's own click. Now only the
  row's text changes. A reaction wheel added with Add had no u_max, Js
  or Omega_max and did not validate; it now starts with the examples of
  the three. A thermal table's cell that names a kind, a node, a part, a
  face, a material or a power load now offers the values there are, in
  an editable choice, and a yes-or-no cell offers yes and no. A new
  thermal row that validates needs a design choice (what each kind of
  row starts with): it is the backlog item "Thermal tables: a new row
  that validates".

## Documentation in Simplified Technical English, group 3: the User Manual (2026-11-30)

`USER_MANUAL.md` is rewritten by the writing standard (decision DOC-1)
and added to `CHECKED` as `GROUP_3` in `tests/test_writing_style.py`.
`scripts/sync_help.py` copied it to `spacemissionstudio/help/`. Group 1
is decisions DOC-1 to DOC-9, group 4 DOC-10 to DOC-15, group 2 DOC-16
to DOC-22.

- **Decision DOC-23: the manual keeps its form of a tutorial and a
  reference.** The 13 numbered sections stay, in their order, with their
  numbers. The SUM (`compliance/docs/SUM.md`), the ICD, the audit tables
  and 15 how-to pages cite "User Manual section N". The how-to form of
  DOC-16 is not used for the full manual. The parts that are tasks are
  numbered steps: the first simulation, the Customize dialog, a scenario
  from an empty one, a Monte Carlo batch, a requirement, one case again,
  a SIL run, a bundle again, the lifetime, the propellant budget. The
  parts that are lists of options, columns, tabs, keys or terms are
  tables: the menus and the **Tools** submenus, the **Settings**
  sections, **Plot units**, the **Problems** columns, the sources of the
  **Calculation** panel, the **X-axis** choices, the **Compare** tabs,
  the **Timeline** actions, the time cursor keys, the camera views, the
  pointing budget columns, the glossary and "Where to go next". **Why:**
  the owner asked for less prose; a table row can be checked against the
  window, one row at a time.
- **Decision DOC-24: the heading of section 6 keeps its words.**
  "6. A tour of the Scenario Editor" uses "scenario editor", a word of
  the list of words not to use. Its anchor `#6-a-tour-of-the-scenario-editor`
  is cited 12 times (`docs/reference/feature-access.md` and three how-to
  pages), by the manual's own contents and by the in-app help, which
  finds a section only by the slug of its heading text
  (`gui/help_dialog.py`). A changed heading breaks these links, and an
  HTML anchor does not work in the help. So the heading line is between
  `<!-- check-writing: off -->` and `<!-- check-writing: on -->`, with a
  comment that tells why. The contents link and the text under the
  heading say "the Scenario area". The comment has no "<...>" text: the
  Qt Markdown reader of the help reads a "<" in a comment as the start
  of HTML and drops the heading after it (found with
  `tests/gui/test_help.py`).
- **Decision DOC-25: every other heading and anchor stays.** Each
  heading has the same text, so each anchor stays (for example
  `#3-starting-the-app`, `#7-reading-the-results`,
  `#open-a-view-in-its-own-window`, `#the-pointing-error-budget`,
  `#which-template-next`, `#reproduce-a-bundle`, `#while-it-runs`). A
  script with GitHub's heading slugs found that all 202 relative links
  into the manual from the Markdown files of SpaceMissionStudio resolve,
  and so do the links and anchors of the manual itself. The manual now
  links "section N" and the named parts to their anchors; the help test
  (`test_every_contents_link_of_the_manual_finds_its_section`) opens each
  of them.
- **Decision DOC-26: the blocks that tests read stay exact.** The
  "Which template next?" table (`tests/test_template_catalog.py`) is
  byte for byte as before. The code blocks (the scenario diagram, the
  `cmake` commands, the `sil` command) and the tables of the flight
  software export, the SIL comparison, the badges, the antenna patterns,
  the flexible arrays, the navigation error and the Monte Carlo
  quantities are as before. The images and their alt texts are as before.
  No " -- " is outside code (`tests/test_gui_strings.py`).
- **Decision DOC-27: no release history in the manual** (as
  DOC-22). "This holds from 1.1.1; the 1.1.0 installers ...", "3.11 to
  3.13 are no longer supported" and "until 2.10.0 this was Run > Budget"
  are gone; the CHANGELOG has them. What a user must know stays: the
  licence before and after 2.6.0, a Monte Carlo batch of 2.14.2 or earlier
  without its processes and dispersions, and a batch of 2.13.1 or earlier
  without its data file record.
- **Decision DOC-28: quoted messages stay as the app writes them.**
  A message with ">" ("Reboost thrust [N] must be > 0") is a code span;
  the long note of an overridden value is a block quote. Each value,
  unit, shortcut, file name, parameter and command of the manual is as
  before, except the corrections of DOC-29. A script compared the
  numbers, code spans and links before and after: the only numbers that
  went are those of the history (1.1.0, 1.1.1, 2.10.0, 3.11, 3.13) and
  "117 MB".
- **Decision DOC-29: stale facts corrected** (each against the code
  or the menu bar of the running window). Each is in the HISTORY entry
  of this work. The main ones: the status bar shows the Basilisk
  version, the reference data, the Earth orientation and the frames only
  when they need attention (**View › Status Bar: All Details** shows
  them always); the Scenario area has no validation message at its
  bottom (the **Problems** panel, the field marks and the counts); Home
  says "6 of 47", not "6 of 37"; the orbit question has **Use the page's
  values**; the header buttons are **3D Model**, **Change History**,
  **Open Monte Carlo Results** and **Reproduce a Bundle** (the menu items
  keep "..."); the third bodies are **Sun** and **Moon**; the duration is
  on the **Environment** page, not "Propagation setup".
- **Found, not changed (no code change in this work):** these texts of
  the app name a place differently from the window:
  - the banner of stale results (`gui/feedback.py`, `show_stale`) says
    "fix it in the Scenario Editor" (the term list calls it the
    **Scenario** area);
  - the **Object** column of the **Problems** panel
    (`gui/workspace_panels.py`, `_AREA_OBJECT`) says "Propagation setup"
    for the problems of the **Environment** page;
  - the term list of `docs/developer/writing-style.md` gives the
    **Reports** button as **Reproduce a Bundle...**; the area header
    shows **Reproduce a Bundle** (a `QToolButton` shows the action's
    icon text, which drops "..."), and the **Run** header shows **Open
    Monte Carlo Results** in the same way.

## Documentation in Simplified Technical English, group 4, the rest: the reference pages and the API page (2026-11-30)

The rest of group 4 (decision DOC-10): the six pages of `docs/reference/`
and `docs/api.md`, rewritten by `docs/developer/writing-style.md`
(decision DOC-1). They are `GROUP_4B` in `tests/test_writing_style.py`.

- **Decision DOC-30: the same rules as the model pages.** Every
  value, unit, measurement, version, source and SRelD, deviation or
  decision reference stays exact (as DOC-11). The rules of the standard
  apply to the prose. A long sentence with a list in it becomes a list;
  a paragraph that compares items becomes a table (the CCSDS tasks, the
  Earth orientation, the solar activity levels, the Mission Sequence
  commands, the probe's measured cost). A script compared the numbers
  of each page before and after: the only ones missing are the release
  numbers of the history of DOC-32.
- **Decision DOC-31: the text that tests read stays byte for byte.**
  The four Python examples of `docs/api.md` (`tests/test_api.py` runs
  them), its function table and the line "`API_VERSION` is 1"; every
  table of `feature-access.md` (`tests/test_feature_access.py` and
  `tests/gui/test_feature_access_gui.py` parse them). Only two cells of
  the API table changed: "Results > Overview" and "Results > Compare"
  are **Results › Overview** and **Results › Compare**. In
  `feature-access.md`, the four command-line features of 2026-11-29 stay
  a list: a table under "## Summary" would be read as status counts.
- **Decision DOC-32: history leaves the reference pages.** As
  DOC-12 and DOC-22, the pages tell what is true now:
  - `limitations.md`, "Known limits of 2.0.0", is "Known limits of this
    version". The space weather of 1.3.0, 2.7.0, 2.8.0 to 2.12.0 and
    2.13.0 to 2.17.0 becomes the file of this version (observations to
    2026-11-18, forecast to 2027-01-02). The Monte Carlo pause that
    2.14.1 removed (SRelD K-48) is gone: it is not a limit now;
  - `limitations.md`, the MRP gains: "No longer a trap", "previously
    applied only by hand" and "Since 2.0.0" are gone; the scaling, its
    test and the templates with their own gains stay;
  - `capabilities.md`: "where 2.0.0 fixed a re-entry reported at once",
    "Run > Budget until 2.10.0" and "(2.0.0; definition of done)";
  - `data-and-standards.md`, "Installing Basilisk": the story of the
    plan ("turned out to be simpler to satisfy than expected") is a
    table of the three installations; `HISTORY.md` keeps the story;
  - `feature-access.md`: "before, only the library read them";
  - `template-coverage.md`: which batch added templates 39 to 47.

  What a user must know stays: a batch of 2.13.1 or earlier, a thermal
  batch or a report of 2.14.2 or earlier, and the packaging runs of
  1.0.0, 1.1.0 and 1.1.1 (the verification evidence).
- **Decision DOC-33: every anchor stays.** No heading changed
  except "Known limits of 2.0.0", which no link uses. The anchors that
  other pages link to stay: `limitations.md#operations-planning`,
  `limitations.md#thermal-analysis` (the CHANGELOG, `thermal.md`,
  `operations.md`, `models/thermal.md`) and
  `capabilities.md#orbital-dynamics--propagation`. Every relative link
  and anchor of the seven pages resolves (a script with GitHub's heading
  slugs).
- **Decision DOC-34: stale facts corrected** (each against the
  code):
  - **The install scripts and Basilisk:** `data-and-standards.md` said
    that the install scripts install `bsk[all]==2.12.0`. The installers
    contain it; `install.sh` and `install.ps1` install only the Basilisk
    that `--basilisk-wheel` (`-BasiliskWheel`) names, and without it
    they install the app alone (`packaging/install.sh`,
    `packaging/README.md`).
  - **The offline table, "Installation":** "You run the installer" and
    a download from PyPI. The installers download nothing: they contain
    the support data (117 MB) and the Earth orientation files (36 MB).
    The row is now "A source installation". The Earth orientation files
    are "included in the installers", not "fetched by the installers".
  - **The space weather file:** "updated 2026-11-15" is 2026-11-19
    (`spacemissionstudio/data/spaceweather/README.md`).
  - **"Planned, not yet built":** it named spherical-harmonics gravity
    away from Earth; Mars has it (GGM2B). It now names bodies other than
    Earth and Mars, magnetometers away from Earth, more integrators and
    more Monte Carlo data for each run.
  - **Names of the window:** the "Reference data dialog" is the
    **Reference data** window; "scenario editor" is the **Scenario**
    area with its JSON page; "Run in SIL mode" is the run mode **SIL
    (flight software in the loop)**; "Record every" is **Record every
    [s]**; "Cancel" is **Cancel Run**; the Mission Sequence's "dedicated
    GUI editor and output console" is the **Mission sequence** page; the
    Monte Carlo view of Results is **Results › Monte Carlo**; the
    Dashboard view is **Results › Dashboard**; the CCSDS export and check
    are **File › Export Orbits as CCSDS...** and **Tools › Check a CCSDS
    File...** (not only the command palette).
  - **Paths with ">":** **Settings › Network › Work offline**, **Settings
    › Network › Open the network log**, **Settings › Reference data**,
    **Reports › Flight Software**, **Run › End of Life**, **Budgets ›
    Propellant**, and the two cells of the API table.
  - Checked and true: 38 commands, 47 templates, five example scripts,
    the templates that `tests/test_template_claims.py` runs, the CI
    coverage limits (90 % and 80 %), the hosts of each download, the
    Chromium flags, four screenshots in the AppStream metadata, `K=3.5`
    and `P=30.0` for 900 kg*m^2, at most 200 facets, the 34 network calls
    of the first audit, the solar activity levels (**Nominal**,
    **Conservative**, **Low**), pillow 12.2.0 and PySide6 6.11.
- **Found, not changed (no code change in this work):**
  - The module docstring of `spacemissionstudio/api.py` lists the
    functions that work without Basilisk without `template`, and says
    that `record` takes "a lifetime, a budget, a sweep or a trade"; the
    function's own docstring also names the design report, the model
    analyses and the re-entry estimate. `api.validate` is annotated
    `-> list[str]`, but returns findings with their rule ids.
  - The module docstring of `gui/mission_dashboard_widget.py` says that
    the Dashboard is for a spacecraft with `comms_pointing`;
    `capabilities.md` keeps that, from the code, without a run of the
    window.

## Documentation in Simplified Technical English, group 6: the compliance documents, stale facts (2026-11-30)

The owner's request (group 1): all documentation updated, nothing stale,
and improved with ASD-STE100 Simplified Technical English. Group 6 is the
compliance documents (`compliance/`). The backlog item asks for the stale
facts only: versions, counts, paths and names.

- **Decision DOC-35: facts only, no rewrite.** The compliance
  documents follow their DRDs, and `compliance/tools/check_drds.py`
  checks each DRD section. The text, the DRD structure and the section
  numbers stay as they are. Only a value that is no longer true changes.
  `tests/test_writing_style.py` does not check `compliance/`, and this
  group does not add it.
- **Decision DOC-36: the generated parts are not edited by hand.**
  `ICD_scenario_fields.md`, `ICD_cli.md`, `SDD_components.md`,
  `SUITP_test_cases.md` and `SVS_test_cases.md` come from
  `build_icd_schema.py`, `build_sdd_components.py` and
  `build_test_specs.py`. `compliance_matrix.csv`,
  `traceability_matrix.csv`, `ics_ccsds_502.csv`, `metrics.md`,
  `metrics.json` and `unreached_code.md` also come from tools. None of
  them changed. A hand-written count that the generated part also gives
  (the components, the test designs) now agrees with the generated part.
- **Decision DOC-37: a record of the past is not stale.** A text
  that says what was true at a date or a release stays as it is: the
  SRelD release entries and its status, `PROGRESS.md`, the phase logs,
  `gap_analysis.md`, `review_log.md`, `summary_report.md`,
  `human_actions.md`, the V&V records in `validation/`, the SPAMR (issue
  1, 2026-10-08: 2239 tests, 99 tagged tests, K-01 to K-09), the SVR runs,
  and every count with "on 2026-10-19" or "the figures are from the date
  of this issue". Only a text that tells the current state changes.
- **Decision DOC-38: the review guide's sizes are current sizes.**
  `reviews/code_review_guide.md` is for a review that is still open (H06).
  Its "Lines" column is `wc -l` of each file (the 85 lines of
  `geodetic_atmosphere.py` still agree), and its package total is the
  SLOC of `compliance/tools/metrics.py` (29,119 in the SPAMR). Both are
  measured again on the same basis: 6,458 lines in scope, 107,793 SLOC in
  the package. The guide's date ("Prepared 2026-10-08") stays.
- **Decision DOC-39: when a fact is not sure, it stays.** A
  statement that cannot be checked against the code, or that needs new
  content and not a corrected value, is listed under "Found, not changed"
  in `HISTORY.md`.

```markdown
## Documentation in Simplified Technical English, group 5: the developer documents (2026-11-30)

The 27 developer documents are rewritten by the writing standard
(decision DOC-1) and added to `CHECKED` as `GROUP_5` in
`tests/test_writing_style.py`: `CONTRIBUTING.md`, `docs/DESIGN.md`, the
22 pages of `docs/developer/` other than the standard, and three folder
READMEs. Group 1 is decisions DOC-1 to DOC-9, group 4 DOC-10 to DOC-15,
group 2 DOC-16 to DOC-22.

- **Decision DOC-40: the design logs keep their content.** The
  decision, progress, design and plan logs of `docs/developer/` record
  what was decided and when. Their decision IDs, numbers, section
  numbers, file and line references, measurements and dates stay as they
  were. Only the prose changed: a long sentence became two, a long
  paragraph was split, a list in a sentence became a list, and
  **Alternatives:** and **Why:** start their own paragraph where a
  paragraph was too long. A historical "today" (a line number, a count
  of that day) is not brought up to date. **Why:** code docstrings and
  tests cite these files by section (for example
  `windows-views-design.md` section 3, `pointing-error-budget-design.md`
  3.2); a log that changes its facts is no longer a log.
- **Decision DOC-41: two blocks are not checked, each for a reason.**
  The lines between `<!-- check-writing: off -->` and
  `<!-- check-writing: on -->` are:
  - the shortcut table of `docs/DESIGN.md`. Its rows are the palette's
    key `Category > Command`, with ">", and
    `tests/gui/test_design_rules.py` reads each row in that form. The
    check reports " > " outside code, and a code span would break the
    test. The text above the table says why it is not checked;
  - the release records of `docs/developer/releasing.md` section 6
    ("Releases", 1.0.0 to 2.17.0). They are a historical record, written
    at each release; `packaging/release_check.py` and `HISTORY.md` cite
    their lessons. A new record goes at their end, inside the block.

  Everything else of the two files is checked. **Why:** the rule allows
  the markers only for a quote or a record that must not change; both
  blocks are such.
- **Decision DOC-42: the release checklist keeps every step.**
  `docs/developer/releasing.md` sections 1 to 6 keep their numbers,
  headings, anchors, commands and the meaning of every step; the
  unattended release procedure (`CLAUDE.md`, "Backlog and release
  procedure") cites sections 2 to 4 and 6. The code blocks are byte for
  byte as before. The lists of the release workflow's steps, of the
  release check's conditions, of the notes' layout and of the eleven
  files are now lists. The GitHub paths are written with "›"
  (**Actions** › "SpaceMissionStudio release" › **Run workflow**).
- **Decision DOC-43: verbatim quotes are block quotes.** In
  `model-analyses-sources.md` three quotes of NASA documents (one with
  "i.e.") stand as block quotes, which the check does not read. A long
  citation separates its parts with semicolons; its words are
  unchanged. A message that the window shows
  (`must be > 0`) is in a code span in `docs/DESIGN.md`.
- **Decision DOC-44: one README is not rewritten.**
  `packaging/legal/texts/python-build-standalone-20261013/README.md` is
  listed with its SHA-256 in the `SHA256SUMS` of its folder. A rewrite
  would make the record wrong, and `SHA256SUMS` is a record of the files
  as read on 2026-11-09. The file stays as it is and is not in
  `GROUP_5`. `compliance/README.md` is in the compliance work, and
  `docs/reference/` is its own group.
- **Decision DOC-45: one heading renamed.** "1. Set up" of the
  developer guide is "1. Prepare the environment" ("set up" is on the
  list of words not to use). Only the guide's own contents linked
  `#1-set-up`. Every other heading of the 27 files keeps its text, so
  every anchor that a document, the code or a test uses stays
  (`#4-generated-files-regenerate-never-edit`, "Messages", "Known gaps",
  the six sections of `releasing.md`).
- **Decision DOC-46: stale facts corrected.** Each is in the HISTORY
  entry of this work. The main ones: `CONTRIBUTING.md` did not explain
  the sign-off that `spacemissionstudio-signoff.yml` and the pull
  request template say it explains; the developer guide named three of
  the seven other workflows and seven of the 22 developer pages;
  `docs/DESIGN.md` said the shell has no menu bar and that the status
  bar always shows the Basilisk version and the reference data; the
  architecture page had no `thermal/`, `operations/` or `legal.py`; the
  upstream-sync page missed the `bsk-opnav` pin and the two workflows'
  `bsk==` pins.
- **Found, not changed (no code change in this work):** none new.
```

## Pointing budget: a gyroscope's angle error from the time between attitude fixes (2026-11-30)

PE-21 (the owner, 2026-11-24) asked for a sourced "time between attitude
fixes [s]", "TBD" until set. With it, Add Scenario Sensors gives a
gyroscope the angle error that its rate noise builds up over that time.
This work builds it. No run, no template result and no golden file
changes.

- **Decision PE-22: the field and the section version 3.** The new field
  is `budgets.pointing.attitude_fix_interval_s`, a sourced value
  (`{"value": ..., "source": ...}`), above 0 s. It is optional. When it is
  absent or a placeholder, a gyroscope stays "TBD", as before. The
  budgets section's own version steps from 2 to 3. The migration only
  sets the version, as the step from 1 to 2 did (PE-17). The scenario's
  schema version does not change. **Why:** a field that 2.17.0 cannot
  read needs a version that 2.17.0 refuses by name; a sourced value is
  the form of every other number of the section.
- **Decision PE-23: the rule.** The device catalog states
  `gyro_noise_rad_s` for a 1 s tick, from the published angle random walk
  (`engine/device_catalog.py`). Over the time T between two fixes, the
  angle error is a random walk of T / 1 s independent ticks:
  sigma = `gyro_noise_rad_s` x sqrt(T x 1 s)
  (`engine.pointing_budget.gyro_angle_error_rad`). It is the same value
  about each body axis, a 1-sigma Gaussian, behaviour "random", as the
  other sensors (PE-15). The contributor's source names the noise's
  source, the rule with its numbers, the tick and the source of T.
  Hand case: 1e-5 rad/s over 100 s gives 1e-4 rad, 20.626480624709636
  arcsec. **Why:** this is the rule that the catalog's conversion
  implies. It is the error just before the next fix, the worst point of
  the interval. The mean over the interval is smaller (by sqrt(1/2) for
  the root-mean-square); a user who wants it can enter it by hand.
- **Decision PE-24: Add Scenario Sensors reads T only when it adds a
  gyroscope.** A contributor already in the list keeps its value when T
  changes later. **Why:** a contributor's numbers belong to the user
  once it is in the list (PE-15); the user can remove it and add it
  again.
- **Decision PE-25: the place in the window.** Budgets › Pointing has a
  second line under the title: **Time between attitude fixes [s]** (empty
  shows "TBD") and its **Source**. A number without a source gets the
  source "TBD", so it stays a placeholder until the user names a source.
  **Why:** one number of the whole budget, beside the line of sight,
  which is the other number of the whole budget.
- **Decision PE-26: tests and records that follow the version.** Six
  version pins of `tests/test_pointing_budget_schema.py` and
  `tests/test_budgets_schema.py` and the fixture `SECTION` move from 2
  to 3 (`docs/ui/TEST_CHANGES.md`). Template 38 has a version 2 budgets
  section, so it is saved at version 3: its file changes on one line,
  and its two hashes in `tests/data/scenario_hashes.json` are recorded
  again (`docs/changes.md`). Its golden file is byte-identical.

## The User Manual after group 3, and the app texts that named a wrong place (2026-11-30)

Branch `docs/ste-user-manual` rewrote the User Manual at the same time
as the backlog run that put group 3 on `develop` (`7e311c0`, decisions
DOC-23 to DOC-29). The merge keeps `develop`'s manual and adds only what
this branch found and `develop`'s manual still had wrong.

- **Decision DOC-47: `develop`'s manual is the base; nine facts and the
  missing commands are added.** Each was checked against the code:
  the code block of section 1 named "Propagation setup" (the
  **Environment** node); **Work offline: no downloads**; **Enable
  spherical-harmonics gravity (Earth, Mars)**, **Sun** and **Moon** in
  **Third-body perturbers** and **Duration [days]** in the steps of
  section 6; **Import IDM-CIC model...**; the solar activity
  **Conservative: MSFC 95th percentile (AD10 operations)** (not
  "Conservative (95th)"); after a run, a Mission Sequence report opens
  **Output**, a live run stays in the **3D View** and a SIL run opens
  **Reports › Flight Software**; the Exports list lacked the Monte Carlo
  report, the design checks, the model analyses, the thermal analysis,
  the operations files and the re-entry estimate; the Reference data
  window's **Import file...** also takes the 433 Eros ephemeris,
  **Roll back...** is for the space weather and the Earth orientation
  only, and it has **Refresh**. The names of the "GUI path" column of
  `docs/reference/feature-access.md` that the manual did not have are
  added where they belong: **Open 3D model editor...**, **Export
  .obj...**, **Apply the model**, **Remove the model**, **Population
  density**, **Generate from the 3D model**, **Size the heaters**,
  **Show on 3D View**, **Open Template 35**, **Remove Operations
  Section**, **Plan** with **Geometry from the last run**, **Run
  robustness** (not "Robustness") with **Replan each draw** and **Save
  batch...**, **Save plan...** and **Open plan...**, the commands of
  **Go › Time Cursor** and of **View › Own Windows**. The headings and
  anchors are `develop`'s, so this branch's renamed headings and its
  link changes in five pages are dropped. `docs/reference/feature-access.md`
  keeps two facts: **Import IDM-CIC model...** and the banner's
  **Re-run** (it said "Run again"). **Why:** the coordinator asked to
  keep `develop`'s manual and add only the corrections it lacks.
- **Decision DOC-48: the app texts that named a wrong place are
  corrected, text only.** The two "Later" items of DOC-9 and DOC-15
  (BACKLOG) are done: the Exports page's paths (**File › Export Orbits as
  CCSDS...**, **Tools › 3D Model... › Export .obj...**, **Run › End of
  Life › Re-entry casualty (preliminary) › Save...**), "Scenario › 3D
  Model..." in the re-entry group and the design checks (**Tools › 3D
  Model...**), the support-data message of `engine/kernels.py` (the
  **Reference data** window, **Tools › Reference Data...**, **Download...
  › Support data**), the tooltip of **Check Reference Data** (the
  **Download...** button of the Reference data window), "the spacecraft
  editor" in the Propellant page's note, two tooltips of the phasing
  formation dialog and the rule `import.power_defaults` (the
  **Scenario** area), and "e.g." in two placeholders ("for example"). No
  golden file or saved output holds these texts (searched). Two tests
  change their expected string only (`docs/ui/TEST_CHANGES.md`).
  **Why:** the window and the documents use the same names. Texts of the
  same kind that the items did not list are a new "Later" item; one of
  them is in a generated output (the flight-software export's
  `TRACEABILITY.md`), for the owner to decide.

## PDF editions, phase 1: the build and the ICD (2026-11-30)

The owner asked for every document, where it makes sense, as a clean,
professional PDF. Phase 1 is the build and the ICD; the other documents
are a backlog item.

- **Decision PDF-1: Markdown to HTML with pandoc, HTML to PDF with
  Chromium through Playwright, laid out with CSS paged media.**
  `scripts/build_pdf_docs.py` (with `scripts/pdf/render_pdf.js`,
  `document.css` and `template.html`) runs pandoc (GitHub-flavoured
  Markdown, tables, footnotes) and prints the page with Chromium. The
  running header, the footer and "Page X of Y" are `@page` margin boxes,
  which Chromium supports since version 131; the cover is a named page
  without them. Bookmarks come from the headings (Playwright's `outline`
  and `tagged` options). No package is added: pandoc, Node.js with
  Playwright and its Chromium, and poppler-utils are tools of the
  developer's machine, like CMake for the flight-software tests, and
  `tests/test_pdf_docs.py` skips the PDF checks without them. Paged.js
  was not needed. **Why:** the simplest path that gives every required
  feature with no new dependency.
- **Decision PDF-2: the contents' page numbers come from a second
  pass.** Each contents line links to its heading, so Chromium writes a
  named destination for every heading. The build reads their pages with
  `pdfinfo -dests` (poppler) and prints the page again with the numbers.
  The number boxes have a fixed width, so the layout does not move; the
  build renders until two passes agree (two in practice, at most four)
  and stops with an error when a heading has no page. **Why:** Chromium
  has no `target-counter()`; this is exact and needs no extra library.
- **Decision PDF-3: the layout.** A4; Inter for the text and JetBrains
  Mono for code, from the app's bundled TTF files (SIL OFL 1.1, which
  allows embedding them in a document); the light theme's neutral colours
  and its accent for links only; the app icon and the name on the cover,
  not the dark banner (print-friendly). A document keeps its own section
  numbers; the build does not number again. The ECSS DRD marker of a
  heading (for example `E.2.1<5.3>`) is a small tag at the right, hidden
  from the bookmarks. Short tables (9 rows or fewer) and code blocks (30
  lines or fewer) stay on one page; a sentence that introduces a table,
  list or code block stays with it; a table repeats its header on each
  page and does not split a row. A long code span in a table breaks after
  its separators; identifiers such as ICD-01 never break. A table of 8
  columns or more would go on a landscape page; the ICD has none.
  **Why:** the owner's list (clean, clear, professional), the app's own
  design tokens and fonts.
- **Decision PDF-4: links.** A link to a file that is part of the PDF
  goes to its place in the PDF; a link to another file of the repository
  goes to that file on GitHub, branch `develop`; an image must be a
  local file. **Why:** no broken file links in a PDF, and an offline
  build.
- **Decision PDF-5: the document control page and the annexes come from
  the source.** The `DRD:` and `Document:` lines give the cover's ID,
  issue, date and DRD; the `**Status:**` paragraph and a section
  `## Change record` go to the document control page, with the software
  version and the commit the PDF was built from. The ICD's generated
  RD1 and RD5 are its annexes A and B, printed as generated (fixed column
  widths; a table without rows prints "None."). The PDFs go to
  `build/pdf/`, already ignored by git, and are not committed. **Why:**
  one source for each fact; generated files are never edited.
- **Decision PDF-6: the ICD is restructured, its facts kept.** The
  status line's history of 17 releases is a change record table. Long
  table cells are sub-sections (5.3.1.1 to 5.3.12.2) with tables of
  key, type, unit and meaning, lists and short examples. The types,
  key names (`size_bytes`, `installed_sha256`) and examples come from the
  code and the test data, and `tests/test_pdf_docs.py` checks that the
  scenario, configuration and mass-property examples load. Three
  corrections from the first restructure: 5.3.2 listed 18 of the 38
  commands under "The commands are", now all 38 in groups; the SIL frames add `HELLO_ACK` and
  `RESET_ACK` and the header offsets from the normative
  `SIL_CONTRACT.md`; the 2.6.0 row says "the external viewer", the name
  that 2.7.0's row already uses. Two more corrections in ICD-04, checked
  in the code: the OMM is written with `MEAN_ELEMENT_THEORY` `SGP4` only,
  not "SGP4/SGP4-XP" (`engine/ccsds_odm.py`, `omm_from_tle`), and an
  `SGP4-XP` OMM is checked but not imported (`tle_from_omm` takes `SGP4`,
  `SGP` and `SGP/SGP4`); the OPM has the osculating Keplerian elements
  and GM for an Earth orbit only (`ccsds_files.py` gives `write_opm` no
  GM for another central body). The DRD headings, the ICD-nn
  identifiers and sections 6 and 7 are unchanged (`check_drds.py`: 0
  problems). The issue stays "1 (draft), 2026-10-08": a new issue number
  is the owner's decision (H01). **Why:** the owner asked for a readable,
  actionable ICD without a changed fact.
- **Decision PDF-7: the ICD is in the writing check.** It is group 6 of
  `tests/test_writing_style.py`. **Why:** the rewrite follows the
  standard; the check keeps it so.

## Save As takes a scenario's own files with it (2026-11-30)

The owner decided on 2026-11-30 that Save As copies the files a scenario
names. This answers the known limit of TPL-B1 (template 43's mesh) and
the reason in TPL-B6 (a project configuration stays behind). The
"Later" item "Save As keeps a scenario's own files" (`BACKLOG.md`) is
done.

- **Decision SAF-1: which files, and from where.** The list is the one the
  reproduction bundle uses. It moves from `reproduction.py` to the new
  module `scenario_files.py` (`references`, `resolve`, `sha256`), and
  `reproduction.py` uses it from there. The project-file feature can use
  it too. Only the files that the schema reads relative to the
  scenario's folder are copied: each `model.meshes[].path` and
  `config_file`. The space-weather and MSFC files
  (`space_weather.local_file_path`, `msfc_file_path`) are read relative
  to the working folder (`engine.spaceweather`), so they stay as they
  are. An IDM-CIC import record and an imported mass-properties file
  name an absolute path. An IDM-CIC import writes its meshes as
  `model.meshes` entries, so these are copied. A flight-software export
  folder (`fsw_exports[].path`) is an output with an absolute path: it
  is not copied. **Why:** the schema says which paths are relative to
  the scenario's folder; the others do not break when the scenario
  moves.
- **Decision SAF-2: the rules of the copy.** Each file goes to the same
  relative path in the new folder, with the folders it needs. An
  absolute path stays as it is. A file with the same SHA-256 there is
  not copied again. A file that is not found, or a path that goes out of
  the scenario's folder (`..`), is not copied: the scenario is saved,
  and a warning names each file and the reason. **Why:** a save that a
  missing mesh blocks would stop work that saves today; a `..` path
  would write outside the folder that the user chose.
- **Decision SAF-3: a template's own files.** Template 43 names its mesh
  `../meshes/43_synthetic_camera.obj` (TPL-B1), outside the templates'
  folder. For a scenario from the templates' folder (Save As of a
  template, or a Customize result), a `..` path that stays in the app's
  `scenarios` folder is copied to its path under that folder
  (`meshes/43_synthetic_camera.obj` in the new folder). The saved
  scenario names the copy there, and the editor reloads it (a new undo
  history). **Why:** the copy stays in the folder that the user chose,
  and the template, its hashes and its golden file do not change.
- **Decision SAF-4: a different file in the way.** The app asks once for
  all such files: **Replace**, **Keep the files there** or **Cancel**
  (the default). **Cancel** copies and saves nothing. The command line
  cannot ask: `--out` refuses with an error that names the files (exit
  status 1), and copies and saves nothing. **Why:** the owner's rule is
  to never overwrite a different file without a question.
- **Decision SAF-5: where it applies.** The Save As of the app (also Save
  of a scenario with no file, or of a template), and the command line's
  `--out` of `ccsds-import`, `generate-constellation`,
  `generate-phasing-formation` and `generate-roe-formation`. For
  `idm-import --out` the copy occurs before the import writes its own
  meshes, so a mesh of the import is not a conflict. The Python API has
  no save function. A Customize result has no file: the app keeps the
  templates' folder as the place of its own files until the first save.
  The status bar says how many files were copied, and its tooltip lists
  them. The copy runs on the GUI thread, as the save does: the files are
  meshes and a configuration of some kilobytes to some megabytes.
  **Why:** these are all the places that write a scenario to a path
  that the user gives.
- **Decision SAF-6: not done now.** A template can now carry a project
  configuration (TPL-B6), but this change adds none. A customized
  template with a relative `config_file` also needs the editor to read
  the configuration from the templates' folder before the first save
  (`MainWindow._scenario_dir`): today such a scenario does not validate
  until it is saved. Template 43's description still says to give the
  mesh's full path after Save As. That text is in the template file: its
  hashes (`tests/data/scenario_hashes.json`) and the scenario hash that
  its runs record would change, so the owner decides (`BACKLOG.md`,
  Later).

## Sensor faults reach the flight software (2026-11-30)

Template 47 found that a sun sensor's or a magnetometer's `fault_mode`
changed its reading only (decision TPL-B5). The Sun heading estimated
from sun sensors and the torque rods' momentum management used their
own copies of the sensors, without the faults. On 2026-11-30 the owner
decided that sensor faults shall reach the flight software. This work
builds it. It is a change of computation for a scenario with a fault in
the loop. No template has one, so no golden file changes
(`docs/changes.md`).

- **Decision SF-1: the flight software's copies take the fault.** The
  copies stay. A copy of a sensor whose `fault_mode` is not "none" gets
  the same fault, set by the same code as the sensor
  (`engine.fsw._set_css_fault`, `_set_magnetometer_fault`): the fault
  mode, the sun sensor's `fault_noise_std`, the magnetometer's axis,
  stuck value, spike probability and spike amount. A copy of a sensor
  without a fault is built as before. **Why:** this is the least
  change. `cssWlsEst` needs one message for the whole cluster, and only
  a `CSSConstellation` of its own devices gives it; to read the
  sensors' own messages, a new module would have to collect them. A
  scenario without faults stays byte-identical, because nothing in its
  build changes.
- **Decision SF-2: a copy draws from the sensor's seed.** The service
  keeps a list of (copy, sensor) pairs. `engine.seeds.link_seeds` gives
  each copy the sensor's `RNGSeed`, after the seeds are assigned (or a
  Monte Carlo run's are dispersed) and before `Reset`. The copy then
  draws the same noise and the same random fault values as the sensor:
  `random` sample by sample, one `stuck_rand` value, spikes at the same
  steps. The provenance lists the sensor's seed for the momentum
  management's magnetometer (`<spacecraft>_desatTAM`). A Monte Carlo
  batch's `run<N>.json` still lists the seed that the Controller drew
  for it, which the run does not use; a case run again sets the same
  link, so it gives the same result. **Why:** the flight software reads
  the sensor that the user sees, with the same random draws ("the same
  seed behaviour"). Without the link, every sun-sensor copy keeps
  Basilisk's default seed (the copies are not models of a task, so
  `assign_rng_seeds` does not reach them).
- **Decision SF-3: what a copy takes, and which magnetometer.** A
  sun-sensor copy has the sensor's direction, field of view and noise
  (as before) and now its fault. It does not take the sensor's bias or
  saturation (as before). The momentum management has one magnetometer.
  It takes the fault of the first magnetometer of the spacecraft that
  has one, but not its noise or bias: it stays the near-truth sensor of
  `build_mtb_desaturation`. **Why:** the owner's decision is about
  faults; a change to noise, bias or saturation in the loop is another
  decision. One stated difference remains: a stuck sun sensor with a
  `saturation_max` below 1 reads that maximum, while its copy reads 1.
- **Decision SF-4: template 47's note, and its hashes.** The note said
  that the copies have no faults. It now says that a fault reaches the
  flight software where the flight software reads the sensors, and that
  this template's flight software reads the true state. The description
  is part of the saved text and of the scenario hash, so both of its
  hashes in `tests/data/scenario_hashes.json` change
  (`docs/changes.md`). Its golden file does not change: the template
  flies Sun-safe pointing from the true Sun direction and has no torque
  rods.

## PDF editions, phase 2a: the user, reference and developer documents (2026-12-01)

The owner confirmed three defaults for phase 2: one PDF for each
document, `docs/reference/io-formats.md` as a companion PDF of the ICD,
and the ICD stays "Issue 1 (draft)". Phase 2a is the documents for users
and developers; phase 2b (the other ECSS documents) is a backlog item.

- **Decision PDF-8: a bundle of Markdown files, one chapter each.** A
  document is one Markdown file (its `##` sections are its chapters, as
  for the ICD) or a list of files in a set order (`Chapter` in
  `scripts/build_pdf_docs.py`). Each file of a bundle starts on a new
  page as a numbered chapter. Its own section numbers follow the chapter
  number ("2.1" in chapter 3 is 3.2.1); a file without numbers gets
  numbers for its `##` sections only. An index page that opens a bundle
  (the how-to and the model README) is an overview without a number. A
  file's own contents (`## Contents` or a `**Contents**` list) and its
  closing "**Next:**" links are not printed: the PDF has its contents and
  its links. Each file's element IDs get their own prefix, so a link to
  a heading of another file of the PDF goes to that heading, and the
  build stops on an internal link without a target. A chapter of a
  one-file manual can start on a new page (`chapter_pages`, the User
  Manual). **Why:** the owner's "one PDF per document" for documents
  that are folders of pages; GitHub's own heading IDs keep every link.
- **Decision PDF-9: the cover of a document without `Document:` lines.**
  `DOCUMENTS` gives its title, subtitle, document ID and audience. These
  documents have no issue: the cover and the control page show the
  document ID, the software version, the date of the last commit that
  changed a source, and the audience. The footer says "Version X.Y.Z"
  in place of the issue. The control page lists every source file and
  says that the changes of each release are in `CHANGELOG.md`. The IDs
  are SMS-UM, SMS-HOWTO, SMS-MMR, SMS-REF, SMS-IOF and SMS-DEV. A file's
  text before its first section (the User Manual's "Other documents"
  table) is an unnumbered first section, "About this manual". **Why:**
  an issue number is an owner's decision (H01); the software version and
  the commit say exactly what the PDF shows.
- **Decision PDF-10: figures.** An image alone in its paragraph is a
  numbered figure ("Figure 3."). Its alternative text, which the
  documents already write as a full description, is the caption. A
  figure is at most 125 mm high, has a thin border, does not break over
  a page, and the sentence before it stays with it. An image inside a
  sentence stays as it is. **Why:** the screenshots are the only images;
  their alternative texts are good captions, so the source does not
  change.
- **Decision PDF-11: what goes in which PDF.**
  - SMS-UM: `USER_MANUAL.md`, with Getting started, Troubleshooting,
    the FAQ, the tips and the glossary as annexes A to E (the user pages
    of the documentation index that have no other PDF).
  - SMS-HOWTO: the 30 how-to pages of `docs/user-manual/`, in the order
    of their index, which is the overview. These pages are not also in
    the User Manual: `docs/user-manual/` holds the how-to guides (its
    README says so), and one page in two PDFs would only make the
    manual longer.
  - SMS-MMR: the README of `docs/models/` as the overview, the 20 model
    pages in the order of its table, then the constants page that it
    links.
  - SMS-REF: the Python API (`docs/api.md`, which the index lists under
    "Reference") and the six pages of `docs/reference/` except
    io-formats.
  - SMS-IOF: `docs/reference/io-formats.md`, the ICD's companion.
  - SMS-DEV: the developer guide and 17 pages of `docs/developer/`, in
    the order of its section 7. The decision logs
    (`model-analyses-decisions.md`, `operations-planning-decisions.md`,
    `system-budget-decisions.md`, `thermal-decisions.md`) and the
    progress logs (`model-analyses-progress.md`,
    `operations-planning-progress.md`, `thermal-progress.md`) stay out:
    they are records of how a feature was built, not guides. Links to
    them go to GitHub.

  No PDF for the other records and working documents of `docs/`
  (`DECISIONS.md`, `changes.md`, the transparency audit, the UX and UI
  overhaul documents, `DOCS_AUDIT.md`, `docs/legal/`) and for
  `DESIGN.md`, which is for GUI code. **Why:** the owner asked for the
  documentation "where it makes sense"; a log that grows with each change
  is read on GitHub.
- **Decision PDF-12: three pages restructured, no fact changed.** Section
  3 of the User Manual ("Starting the app"), nine pages of one nested
  list, has five sub-sections: the parts of the window; fields, menus and
  the command palette; the panels; the top bar, the notes and the status
  bar; Home. The Known limitations page, a list of about 470 lines
  without a heading, has eight group headings before its existing four
  sections. The table of decisions in the IDM-CIC design note had a
  blank line after IDM-18, so IDM-19 to IDM-32 showed as one paragraph
  of cells, on GitHub too; the blank line is gone. No heading or anchor
  that other pages link to changed. `scripts/sync_help.py` copied the
  manual to the app's help. **Why:** each was a wall of text in the PDF;
  sub-headings put them in the contents and the bookmarks.
- **Decision PDF-13: one test for each PDF.** `tests/test_pdf_docs.py`
  builds each new PDF once and checks these items:
  - the cover, and the control page with every source and the commit;
  - "Page X of Y" and the running header on every page after the cover;
  - each contents line, in order, with the page that holds its heading;
  - a bookmark for each heading;
  - every heading of the sources in the body;
  - every image as a numbered figure, and in the PDF file;
  - no word within 10 mm of the page edge.

  Unit tests check the chapter numbers, the parts left out of the print,
  the figures and the links between chapters. Another test fails when a
  page of the four folders is in no PDF and not in `LEFT_OUT`. **Why:**
  one test per PDF builds it once, also with pytest-xdist; the checks
  are those of the ICD.

## Transparency, part 2: the owner's answers (2026-12-01)

Testers say the app is a black box: they did not find the tools of
2.0.0, found them too shallow, and saw that the tools stop at the edge
of the simulation. The plan, `docs/developer/transparency-design.md`,
had five open questions. The owner answered them on 2026-12-01.

- **Decision TR-1: "Trace every number" comes first.** Release R1a (the
  trace core) is built first, then R1b (coverage and the deep trace),
  then R2 to R6 in the design's order. **Why:** each other release
  explains or changes numbers; a user must first see where a number
  comes from.
- **Decision TR-2: the exported script shows the real Basilisk calls.**
  The script is the Basilisk-level script (R3b), not only the API call
  with marked values (R3a). So the R2 pipeline, with its build journal,
  comes before the R3 script; R3a is a step inside R3. **Why:** a script
  that hides the Basilisk calls is one more black box.
- **Decision TR-3: reproduction within 1e-6, relative.** An exported
  script and a deep trace must reproduce a run within 1e-6 of each
  series' scale, as `spacemissionstudio reproduce` compares. Bitwise
  equality is not required. **Why:** bitwise equality forces the script
  to follow the build's exact call order and holds only on one machine;
  1e-6 is the tolerance users already rely on.
- **Decision TR-4: step and inspect is a separate debug-run mode.** A
  normal run carries no watch probe and no decision log. The decision
  logs of the controllers (the plan's kind E traces) therefore move from
  R1a to the debug run of R5. R1a gives a logged series its lineage
  (which module logged it and what configured it), which costs nothing
  per step. **Why:** normal runs, Monte Carlo batches included, keep
  their speed and their memory.
- **Decision TR-5: Python overrides live in installed plugins only.**
  The scenario file holds no override code. Edits to the scenario values
  in a script's marked section come back into the app; other custom code
  stays in a plugin or in a script block of the mission sequence, and an
  edit outside the marked sections is refused with that reason. **Why:**
  a scenario file stays data that can be shared without running code;
  plugins already have the consent and the version records.
- **Decision TR-6: the plan is a developer document.** The design is
  `docs/developer/transparency-design.md`, checked by the writing test,
  and a chapter of the Developer Guide PDF (`scripts/build_pdf_docs.py`,
  decision PDF-11). R1a is cut into pull requests, one slice each
  (design section 8).
  **Why:** each slice can be reviewed and passes the checks on its own.
- **Decision TR-7: the audit's header says what happened.** The header
  of `docs/transparency_audit.md` said that nothing was implemented. It
  now says that 2.0.0 implemented most of its section 9, points to the
  CHANGELOG and the design, and says that the line references describe
  the code of 2026-10-29. The body is unchanged. **Why:** a tester read
  the old header and got a wrong picture; the body is a dated record.
- **Decision TR-8: the releases are weekly backlog slices (the owner,
  2026-12-01).** R1a to R6 go into `BACKLOG.md` "Next release" as
  ordered slices of at most about 8 hours, each with its goal, files,
  tests, done criteria and "After:" ids (`TR-R1a-01` to `TR-R6-21`), so
  that the scheduled weekly run works on them continuously. The owner set
  the order of "Next release": PDF phase 2b (in progress on another
  branch) and the thermal tables' new row; the four small items moved
  from "Later" (the theme switch's JSON error, the texts that name a
  place differently with the flight-software export's `TRACEABILITY.md`,
  the sun-sensor copies' seed, template 43's note with its hashes); a new
  item to attach the PDF editions to each release; the project file, the
  pointing budget's scope C and Monte Carlo phase C, moved from "Later"
  and cut into slices; then the transparency slices. Scope D of the
  pointing budget stays in "Later". The slices of R1a that this work
  builds are marked **In progress**; `CLAUDE.md` now says that the run
  skips such an item, skips an item whose "After:" slice is not done,
  works in order, and may stop near the end of its budget. The choices a
  slice would otherwise ask for are in the design's section 9.1 (for
  example: the templates' descriptions do not change for TR-R1a-27).
  **Why:** the owner's request; a weekly run cannot finish a 20-hour
  item, and a slice that needs no choice can be done unattended.

## Trace every number, slices TR-R1a-01 and TR-R1a-02: the trace record version 2 and the equation catalogue (2026-12-01)

Design `docs/developer/transparency-design.md` section 5.2.

- **Decision TR-9: the catalogue holds the general form; the trace keeps
  its own text.** `engine/equations.py` has one entry per equation: id,
  title, the general form, the result's symbol and unit, the reference
  and the anchor of its section in `docs/models/`. A trace names its
  entry by `equation_id` but keeps its own `equation` text, which can
  hold the case at hand (a plugin's model name, the disposal kind, the
  sweep that gave a value). The catalogue does not repeat the inputs'
  symbols: the trace has each input's symbol and unit. **Why:** the
  `--explain` text and the records stay as they were, the general form
  is written once, and the app can open the model page from the id.
- **Decision TR-10: the code of a trace is found, not written.** A new
  `Trace` without `code` takes the module and function of its caller,
  past functions marked `@trace.helper` (`_sum_trace`, the budget's
  `add`, `_entered_trace`, `_flown_trace`, the summary's `add`) and
  lambdas. The code objects are compared by `id` (a code object hashes
  its whole body); each (module, function) shares one `Code`. Measured:
  a budget with every contributor takes about 0.1 ms longer (about 1.0
  against 0.9 ms; 14 000 traces in 200 budgets); the link budget and the
  run summary differ by less than the noise. No simulation step changes.
  **Why:** 56 sites name their code without an edit each, and a new
  producer cannot forget it.
- **Decision TR-11: a ref is read from the source text.** `Quantity.ref`
  is optional; `Quantity.link` gives it, or the ref that the source text
  names: `scenario:` a field of the scenario or of a spacecraft (checked
  against the schema), `parameter:` a registered parameter, `constant:`
  a name of `constants.py`, `last run:` the series' name (and `column N`),
  `trace:` the quantity of another trace. A description ("the orbit
  thruster's isp_s") or an unknown name gives none. Of the 223 such
  sources in a budget, a link budget and a run summary, all but the
  rounded Boltzmann constant give a ref. **Why:** the existing producers
  give navigable sources without a change, and a producer can still set
  an explicit ref (a series sample with its index).
- **Decision TR-12: version 2 adds keys, never removes one.** `to_dict`
  writes `trace_version` 2 and keeps every key of version 1; `from_dict`
  reads both. `id` stays empty until a container names the trace (the
  `trace.json` slice); `kind` is `analysis` for all producers today.
  The golden fingerprints leave traces out (`tests/golden_capture.py`),
  so no golden file changes. **Why:** older readers of the records keep
  working.
- **Decision TR-13: two selectable models fill `model`.** The solar
  degradation and the atmospheric gases name the parameter, the model
  and its plugin. The margin policy changes only parameters, which the
  inputs already name with "(set by ...)". **Why:** these are the two
  traces whose equation depends on a model choice.

## Trace every number, slices TR-R1a-03 to TR-R1a-07: series lineage and the graph snapshot (2026-12-01)

Design `docs/developer/transparency-design.md` sections 5.2 and 5.3.

- **Decision TR-14: the lineage comes from rules on the series' names,
  not from a call at each `result.add`.** `engine/lineage.py` holds one
  rule per series family (44 rules): a pattern on the name with the
  spacecraft, the ground station and the device as groups, and the
  producer, module class, ModelTag, message, field, the scenario fields
  and parameters that configure it, the series it is derived from, the
  function and the model page. `SimulationService._extract_results`
  applies them once per read; `lineage.for_result` gives the same for a
  result read from disk (the run store has no lineage today) or made by
  hand. **Why:** `_extract_results` (about 100 sites) stays as it is;
  one table serves new and older runs (the design's item for older
  runs); the names are already tested against real runs
  (`engine/series_names.py`), so a test can check every series of every
  template without running it.
- **Decision TR-15: the rules are checked against the real graph.**
  `tests/test_lineage.py` checks, for each template without a run, that
  each predicted series has a lineage with references that resolve
  (fields of the schema and spacecraft or stations of the scenario,
  registered parameters) and a model page that exists. With Basilisk,
  short runs of templates 05, 07, 21 and 26 check that each Basilisk
  module named writes the message named, and that each of the app's own
  modules is in the graph. Short runs of 14 templates and a reading of
  the code fixed the tags of the disturbance recorder, the panel
  degradation, optical and landmark navigation. A solar array's deflection comes from a state
  effector of the hub, which is not a module of the task: its lineage
  says so. **Why:** a rule that drifts from the code fails a test.
- **Decision TR-16: the graph is read once per run, when the results are
  first read.** `engine/pipeline.py: snapshot` keeps, from Basilisk's
  `GetMessageConnectionGraph` (public API, recorders left out), each
  module's tag, process, task, period, priority, index and output
  messages, and the connections. Measured: 3 to 16 ms for the templates
  (38 modules for template 26). A one-day run of template 26 took 69.3 s
  against 69.7 s before, and 76.6 s against 76.4 s (noise of the shared
  machine); reading the results took 33 to 35 ms in both. A simulation
  class without the graph (a test double), or an error, gives an empty
  snapshot and a lineage without task and priority: the lineage never
  stops a run. **Why:** the cost is below the noise, and the 2 % limit of
  the design is far away.
- **Decision TR-17: `configured_by` is a hand table until R2.** Each rule
  lists the scenario fields and parameters that configure its module
  (for example the orbit, the gravity and the integrator for the hub's
  state). R2's build journal replaces the table with what the build read
  (slice TR-R2-21). Where one series has two possible producers (the
  attitude from the navigation module or, without one, from the hub;
  the density from the model that the scenario chooses), the rule names
  the usual one and its note names the other. **Why:** the simplest table
  that is right for the templates; the note keeps the exceptions visible.

## Trace every number, slices TR-R1a-08 to TR-R1a-10: a trace for any plot point (2026-12-01)

Design `docs/developer/transparency-design.md` section 5.3 item 4.

- **Decision TR-18: an element is computed again with the run's own
  function.** `engine/point_trace.py` computes an osculating element at a
  sample with `engine.service._osculating_elements` (Basilisk's
  `rv2elem`) on the recorded position and velocity at that index and the
  run's `central_body_mu_m3_s2`; a mean element goes on through
  `_mean_elements` with the Earth's radius and J2 that the build gives
  the map. The trace adds the distance, speed, energy, angular momentum
  and eccentricity as intermediates, for reading only. Tested at 11
  samples of both spacecraft of template 05: equal to the series within
  1e-12, relative (in practice the same bits). **Why:** the same code
  gives the same number; a copy of the formula could drift.
- **Decision TR-19: any other sample is its recorded value with its
  lineage.** A Basilisk-recorded, logged or other computed series gives
  the sample's value, time, index, a ref to the series at that column and
  index, and the lineage's module, tag, message and field (or function)
  in the notes. The design's list for kind D also named the altitude and
  the elevation: the altitude is a figure of the run summary, not a
  series (its trace exists), and the elevation of an access is recorded
  from Basilisk's `groundLocation`, so it is a sample. The navigation
  errors and the small body's relative state get a sample trace with
  their lineage (`derived_from`), not a computation again. **Why:** what
  the user needs at a point is where the value came from; computing
  again is kept for the values that the app itself derives.
- **Decision TR-20: between two samples, the readout's interpolation.**
  `point_trace.at(result, name, column, time_s=t)` gives the sample at
  that time (within 1e-9 s), else the linear interpolation of the two
  samples around it, with both samples' traces as inputs (refs of kind
  `trace` by id). Nothing is stored: a point trace takes microseconds.
  **Why:** the readout and the plot show the interpolated value; the
  trace must explain that value, not the nearest sample.

## Trace every number, slices TR-R1a-11 to TR-R1a-16 (part): "How was this computed?" and the panel (2026-12-01)

Design `docs/developer/transparency-design.md` sections 5.4 and 7.

- **Decision TR-21: one command and one context-menu item; the key on
  the window only.** `gui/trace_affordance.py: install(widget, provider,
  show)` gives a widget that shows a number the context-menu item **How
  was this computed?** (or **Why this value?**) and a provider of its
  explanation. **View › How Was This Computed?** (`view.how_computed`,
  `Ctrl+Shift+I`, free before; in the palette with "why", "trace", "how
  computed", "equation", "source", "provenance") asks the focused widget,
  or its nearest parent with a provider; without one it shows the panel
  and says what to focus. The item of a widget has no shortcut of its
  own: two actions with one key in one window are ambiguous in Qt, and
  neither fires. The Overview cards keep their tooltip ("Show how this
  was computed"), which a test quotes. The 16 px icon on hover is not
  built yet: the slice stays open for it. **Why:** one name and one key,
  and nothing new is drawn until the user asks ("calm by default").
- **Decision TR-22: the panel keeps its name until the discoverability
  slice.** View › Calculation stays as it is (four GUI tests reach the
  panel by that name); TR-R1a-26 renames it to Trace with the logged
  test changes. The panel now shows, under the reference, the equation's
  catalogue entry and model page, the kind, the model in effect and the
  code; for a value of a series, a value sheet "How the series was made"
  from the lineage; and **Copy JSON** (the trace record with the
  lineage). The inputs keep their two lines (value, then source), which
  a narrow dock needs. **Go to** beside a source that names a parameter
  opens its row on Scenario › Assumptions; one that names a series shows
  its plot and puts the time cursor on the sample; one that names a
  field shows the Scenario area's Overview and names the field in the
  status bar, until the field paths (TR-R1a-18, TR-R1a-19) let the
  window focus the widget. **Why:** each source that the app can open
  today opens; the others say where to look.
- **Decision TR-23: "Why this value?" reads the readout as the readout
  reads the series.** A row of the readout of Results › Plots has **Why
  this value?**: the trace of that series and column at the readout's
  time (`engine.point_trace`). A stepped or wrapping series holds its
  last sample, as the readout shows it; another series gives the linear
  interpolation, with the traces of both samples in the explanation, so
  **Open** reaches them. The explanation carries the series' lineage.
  The value is in the series' own unit; the readout may show a display
  unit (degrees for radians). **Why:** the trace explains the number on
  the screen.

## PDF editions, phase 2b: the other ECSS documents (2026-12-01)

Phase 2b is the backlog item that phase 2a left: the other 15 ECSS
documents of `compliance/docs` as PDF files. The owner confirmed the
defaults: one PDF for each document, and each document keeps its issue
number. A new issue is the review's decision (H01).

- **Decision PDF-14: which documents, and how each is printed.** The 15
  documents with a `DRD:` line other than the ICD each get one PDF:
  SMS-SRS, SMS-CSD, SMS-SDD, SMS-SUM, SMS-SDP, SMS-SPAP, SMS-SMP,
  SMS-SVerP, SMS-SValP, SMS-SUITP, SMS-SVS, SMS-SVR, SMS-SRF, SMS-SPAMR
  and SMS-SRelD (`DOCUMENTS` in `scripts/build_pdf_docs.py`, in the order
  of the life cycle). Their generated parts are annexes, printed as they
  are: `SDD_components.md` (annex A of the SDD), `SUITP_test_cases.md`
  (annex A of the SUITP) and `SVS_test_cases.md` (annex A of the SVS),
  each the document's RD1. The cover takes the ID, issue, status, date
  and DRD from the document's own lines, as for the ICD; the text after
  the date of the `Document:` line ("release lines updated 2026-10-14;
  ...") is the control page's note. The `**Status:**` paragraph with the
  lists right after it goes to the control page; the text after it (the
  CSD's note on `engine/frames.py`, the SDP's note on the SCMP) is the
  first section, "About this document". The SRS's status was written
  "**Status: draft ...**"; it is now "**Status:** draft ...", the form
  of the others. The coding standard, the dependability and safety
  analysis and the security analysis have no DRD; they are not among
  the 15 and are in `LEFT_OUT` with that reason. **Why:** the owner's
  defaults; one source for each fact; the backlog item named 15
  documents.
- **Decision PDF-15: what the layout adds.** A table row whose first
  cell is empty continues the row above: no rule between them, so that
  a requirement written one sentence per row reads as one entry, and the
  rows can break over a page. A date such as 2026-11-30 never breaks at
  its hyphens, like an identifier. The generated test-case tables get
  fixed column widths, so that "Requirements", "integration" and
  "Qt (offscreen)" fit. The SDD's component table stays on portrait
  pages with the browser's column widths: on landscape pages, or with
  fixed widths, its long "Uses" lists made rows taller and the PDF grew
  from 44 to more than 70 pages. The SRelD's table of known problems
  gets fixed widths, so that the problem has the widest column. The
  SRelD's contents list its sections and the release records, not each
  record's sub-section. The first build
  of the SUITP stopped on page 86 of about 90: a docstring that quotes
  "Customize: <template name>" became an HTML `<template>` element, which
  hides all that follows it (on GitHub the words disappear). The
  generator `compliance/tools/build_test_specs.py` now writes a "<"
  outside a code span as `&lt;`, and the regenerated list reads the
  same on GitHub and in the PDF. **Why:** each fault was seen on the
  pages; the generator, not the generated file, is the place to fix it.
- **Decision PDF-16: the documents restructured, their facts kept.** No
  requirement, identifier, DRD heading, section number or traceability
  changed: the audit's assessments cite "SMP.md 10.1", "SVR.md 4.6",
  "CSD.md section 9" and others, `build_sdd_components.py` reads the
  SRS's requirement rows, and `check_drds.py` finds every DRD section.
  New sub-sections take numbers below the existing ones. Per document:
  - SRS: each requirement of section 5 and each evidence cell of the
    validation matrix is one sentence (or one test file) per row, below
    the row with the identifier and the source; the words are the same
    (checked word by word). An abbreviations table.
  - CSD: the sentence of almost 600 words that said what each version
    changed in frames and time is a change record table; section 9's
    table of eight columns is a summary and a sub-section per frame
    (9.1 to 9.6) with the same six items.
  - SDD: the status's version history and the trade-offs cell are
    lists; the module groups of 4.1 and the GUI run of 4.2 are lists.
  - SDP: the release lines of 4.2, one paragraph of 29 releases, are a
    table of release, date and contents; the review set is a list.
  - SUM: the navigation rail's areas are a table; the paths use "›".
  - SRelD: the status, 1,630 lines of release history, is now one
    paragraph about the current release. A change record lists each
    release with its time of publication. The new section 8 "Release
    records" holds the record of each release, newest first, with "How
    X was tagged and published" under it. The 25 sentences of digests
    are tables of file, size and SHA-256 (every digest and size
    checked). The known problems and the release overview are one
    sentence per row. Section 5.1's lines are lists.
    `docs/developer/releasing.md` section 3 says where the next release
    goes: a row of the change record and a record at the top of section
    8.
  - SVR: 4.6 has sub-sections 4.6.1 to 4.6.6; the SRS-Q-01 cell is a
    list. SRF: the table of seven columns is two tables; the sub-sections
    of section 4 are numbered 4.1 to 4.4. SMP: the requalification cell
    is the procedure 8.1. SPAMR: the inspection cell is a list.
  - Every document has an abbreviations table in its section 3.

  Three corrections, none of a fact: three blank lines inside the
  SRelD's table of known problems cut it in four (K-31 to K-52 showed as
  paragraphs of cells, on GitHub too); they are gone. The record of
  2.14.1 in the SRelD holds only its publication: the text after it was
  2.14.0's, and is now under its own heading. The documents name the 3D
  viewer that 2.7.0 removed "the external viewer", as the ICD does since
  phase 1; a module path and a repository that carried its name are
  described in words. Three stale facts are left for the owner (BACKLOG,
  Later): SUM 7.4 says the window has no menu bar (2.8.0 added one), CSD
  section 3 says no exchanged data has quaternions (the AEM of 2.10.0
  has them), and the 2.14.1 record has no contents. **Why:** the owner
  asked for each document restructured like the ICD, with no fact
  changed.
- **Decision PDF-17: the 15 documents are in the writing check.** They
  join the ICD in group 6 of `tests/test_writing_style.py`. The check
  found 250 sentences, paragraphs and words to change, 182 of them in the
  SRelD's release history; each is rewritten into shorter sentences or
  lists, with the same facts. Tables are not checked for length, so the
  requirement statements of the SRS keep their words. **Why:** decision
  PDF-7, for the same reason.
- **Decision PDF-18: the tests.** `tests/test_pdf_docs.py` builds each
  of the 15 PDFs once and checks the cover (ID, issue, date, DRD,
  version), the control page (status, change record, sources, commit)
  and then the checks of every PDF (decision PDF-13), which are now one
  function. The bookmarks are read also from the PDF's compressed object
  streams, where a large PDF keeps some of them. Unit tests check the
  status split, the note, the continued rows, the dates, that no table
  of the 15 documents falls apart, the SRS's rows, the SRelD's change
  record against its records, the CSD's frames, and that every file of
  `compliance/docs` is in a PDF or in `LEFT_OUT`. **Why:** as decision
  PDF-13.
- **Decision PDF-19: the three stale facts corrected.** The owner asked
  for them to be fixed with the merge of `develop` into this branch
  (2026-12-01). Each was checked first. SUM 7.4 now names the menu bar
  (File, Edit, View, Go, Run, Tools, Help; `gui/menu_bar.py`, CHANGELOG
  2.8.0) and View › Menu Bar, which hides it. CSD section 3 now says
  that attitudes are MRPs in the inputs and results, and that the AEM
  2.0 of the operations planner has quaternions since 2.10.0: the
  rotation from EME2000 to the body, [BN], `Q1 Q2 Q3 QC`, scalar last
  (`engine/ccsds_adm.py`, O-20). The SRelD's record of 2.14.1 now holds
  its contents, from CHANGELOG 2.14.1 and HISTORY's "Release 2.14.1
  prepared" and "published". **Why:** they were wrong, and the code and
  the records say what is right.

## PDF editions in the repository (2026-12-01)

The owner asked for the PDF editions in the repository (2026-12-01):
"I want them in the repo as well, make sure of that." The 22 PDFs of
`scripts/build_pdf_docs.py` are now committed, and each release
rebuilds them.

- **Decision PDF-20: qpdf compresses each PDF, and the build refuses one
  of 10 000 KiB or more.** Chromium writes the tagged structure tree
  (some 88 000 structure elements in the SUITP) as plain, uncompressed
  objects. The 22 PDFs were 61.7 MB in total, and the SUITP alone 19.1
  MB. `qpdf --object-streams=generate --compress-streams=y
  --recompress-flate --compression-level=9` puts these objects in
  compressed object streams. The PDFs are then about half the size (the
  measured values are in HISTORY), and they stay tagged (`pdfinfo`
  says "Tagged: yes"). After the compression, `qpdf --check` must pass.
  The repository's pre-commit hook `check-added-large-files` refuses a
  file over 10 000 KiB, so the build refuses a PDF of 10 000 KiB or more
  with a message that says what to do (`MAX_PDF_KB`). qpdf is a tool of
  the developer's machine, like pandoc: not shipped, not pinned, and
  named in the error when it is missing (`docs/THIRD_PARTY_ASSETS.md`).
  **Why:** the tags are for screen readers and must stay; qpdf is the
  smallest tool that compresses without changing the content, and it is
  in every Linux distribution. Removing the tags would make the files
  smaller, but less accessible.
- **Decision PDF-21: the PDFs are in `docs/pdf/`, with stable names.**
  Each is `SMS-<ID>.pdf` (the `output_name` of its document), next to a
  `README.md` with a table: the document, its ID, its page count and
  what it contains. The documentation index, the README and the
  developer guide link the folder. `.gitattributes` already treats
  `*.pdf` as binary. **Why:** the owner asked for them in the
  repository; a stable name keeps the links good from one release to
  the next.
- **Decision PDF-22: the PDFs match the last release, and each release
  rebuilds them.** The release pull request rebuilds them after the
  version step and the other records, from a commit that holds the
  records: `python scripts/build_pdf_docs.py --all --out docs/pdf`. A
  build into `docs/pdf` also writes the page counts into its README.
  `tests/test_pdf_docs.py` checks that each PDF of the builder is in
  `docs/pdf/` (and no other), is under 10 000 KiB, shows the version of
  `pyproject.toml` on its cover, and has its page count in the README.
  The test reads the cover with Qt's own PDF module (PySide6), not
  poppler, so it runs in CI, where poppler is not installed. A release
  that steps the version and does not rebuild fails it. The PDFs are not
  rebuilt between releases: the Markdown is the current text, and
  `docs/pdf/README.md` says so. `docs/developer/releasing.md` section 3
  and the release procedure of `CLAUDE.md` have the step. **Why:** a
  rebuild at each merge would add some 30 MB to the history each time;
  one rebuild per release keeps the PDFs and the release together.
- **Decision PDF-23: the release attaches the committed PDFs.** The
  backlog items REL-PDF-01 and REL-PDF-02 now attach the 22 files of
  `docs/pdf/` of the tagged commit; the runner installs no PDF tool and
  builds nothing. Each estimate falls from 4 hours to 1.5 hours. The
  workflows do not change in this pull request. **Why:** the PDFs are
  already built and checked in the release pull request; a second build
  on the runner would need pandoc, Chromium, poppler and qpdf there, and
  could give a file that differs from the committed one.

## Thermal tables: a new row that validates (2026-12-02)

The backlog item of decision FA-27. Add on a thermal table put an empty
row there, so the spacecraft did not validate until each needed cell was
typed, and the strict field test (FA-25) could not show Add and Remove.

- **Decision FA-28: each kind of thermal row starts valid.** Add on a
  thermal table puts a row that validates against the spacecraft
  (`ThermalGroup.new_record`):
  - a node: "node N" (the first free number from the row count on), no
    part, a capacitance of 1000 J/K (about 1 kg of aluminium; a node
    without parts has no other capacity);
  - a face entry: the first part of the 3D model, in the model's order,
    and its first face without an entry ("" first, for every face of the
    part), on the node that holds the part, else on the first node;
  - a conductor: kind "value", 0.1 W/K, between the first two nodes; a
    heat pipe: 1 W/K, with the schema's operating range and off value; a
    radiative link: 0.01 m²;
  - a dissipation: 0 W on the first node; a heater: 0 W on the first
    node, on below 0 °C, off above 5 °C. A new heat load adds no heat
    until its power is typed;
  - a case: the Monte Carlo's case when no case has its name (the first
    case replaces the presets the Monte Carlo can name), else the first
    preset no case has (nominal, hot, cold), with that preset, else
    "case N", nominal;
  - a dispersion: the first parameter no dispersion draws (the solar
    flux, the planet's infrared, then what a sensitivity varies), 10 %
    relative, normal (the old row's values). Before the first
    dispersion, the Monte Carlo's case is set to one that exists.

  A row that needs nodes or a 3D model that is not there is not added;
  the status line says what to add first. **Why:** as Add does for a
  device (FA-27), a new row is valid at once; the values are small and
  plain, so the user sees what to replace, and a heat load of 0 W
  changes no result until it is typed.
- **Decision FA-29: the thermal buttons name their row, and Remove
  takes the current row.** One tab holds several tables (Couplings,
  Heat loads), so each Add and Remove names its row ("Add heat pipe",
  "Remove heat pipe"), as "Add step" and "Add point" do. With no row
  selected, Remove takes the row of the current cell: a header that
  moves the current cell clears the selection. The nine fields of
  `ThermalConfig` and `ThermalMonteCarloConfig.dispersions` leave
  `NOT_IN_A_FORM`; the page `spacecraft_33` of the strict test claims
  the nine, and `spacecraft_34` claims the dispersions with the rest of
  the Monte Carlo record. 577 of the 680 fields now pass, and 76 have
  their reason. **Why:** "Remove" alone did not say which table it
  acts on, for a user or for the test.

## Four small fixes: the JSON page, place names, sun-sensor seeds, template 43's note (2026-12-02)

Four items of the backlog, done together.

- **Decision JV-1: a change of format is no edit of the JSON page.**
  `QPlainTextEdit.textChanged` also comes when only the format of the
  text changes. A theme switch gives the highlighter new colours, so the
  page took it as an edit and applied its text after 500 ms. The page
  is filled when it is first shown, so its text was empty: "JSON view:
  line 1, column 1: Expecting value". A page not shown since a form
  edit would have applied its older text over the form. The page now
  keeps the text it last showed or applied, and a change that leaves
  the text equal to it is no edit (`ScenarioJsonView._on_text_changed`).
  **Why:** the smallest fix at the cause; the highlighter and the theme
  switch stay as they are.
- **Decision DOC-49: the other texts that named a place differently.**
  The status bar's reference data tooltip, the thermal analysis's
  albedo-map warning and the start-up download's space weather tooltip
  name "the Reference data window (Tools › Reference Data...)" and
  "Scenario › Environment" (its **Local file** field). The tooltips of
  the ROE formation dialog and of a station's receive gain name "Scenario
  › Spacecraft › (name)" and the section **Power / propulsion / link
  budget**. The flight-software export's `TRACEABILITY.md` (a generated
  output; the owner allowed the change on 2026-12-01) names
  "Scenario > Spacecraft > (name)" and the section where each group is:
  the momentum dumping and the magnetic momentum management are on
  **Power / propulsion / link budget** (it said "Power / propulsion" and
  "Sensors / actuators"), and the inertia is in **Center of mass and
  moments of inertia** (it said "Principal moments of inertia"). The
  file keeps its ">" between the steps. `docs/troubleshooting.md` quotes
  the support-data message as the app now writes it. A new test
  (`tests/test_place_names.py`) checks that no string of the package
  (docstrings aside) names the "Reference data dialog", the "Propagation
  Setup dialog" or the "Spacecraft editor", and that each place of
  `TRACEABILITY.md` is a section and a group of the spacecraft's page.
  One test changes its expected string only (`docs/ui/TEST_CHANGES.md`).
  **Why:** the window and the texts use the same names (DOC-48).
- **Decision SF-5: each sun-sensor copy of the estimate has its
  sensor's seed, with a fault or without.** The copies in
  `fsw.build_css_sun_estimation` are no models of a task, so
  `seeds.assign_rng_seeds` does not reach them. A copy of a sensor
  without a fault kept Basilisk's default seed, so the noisy copies drew
  the same noise (audit E5). Now each copy goes to `seed_links`, as SF-2
  does for a faulted sensor, and draws the noise of its sensor's
  reading. A change of computation for a scenario that uses
  `use_css_estimation` with noisy sun sensors; template 14, the only
  template with the estimate, has no noise, so no golden file changes
  (`docs/changes.md`). The test that said "no copy takes a sensor's
  seed" for template 14 now counts one link per sun sensor; its estimate
  check is the same. **Why:** the flight software reads the sensor that
  the user sees, as SF-2 says for a fault.
- **Decision SAF-7: template 43's note says what Save As does.** The
  note now reads "Save As in another folder copies the mesh to
  meshes/43_synthetic_camera.obj there, and the saved scenario names the
  copy" (SAF-3). The owner allowed the change of the description and of
  its two hashes on 2026-12-01 (`docs/changes.md`). The generator's text
  (`scripts/_template_descriptions.py`) is the same. **Why:** the old
  note asked for work that Save As now does.

## PDF editions with each release, REL-PDF-01: the release workflow (2026-12-07)

The backlog item REL-PDF-01 (decision PDF-23).

- **Decision PDF-24: the Linux job takes the PDFs, and
  `build_pdf_docs.py --list` names them.** A new step of the Linux job
  of `.github/workflows/spacemissionstudio-release.yml` reads the names
  from `scripts/build_pdf_docs.py --list` (no PDF tool needed: the list
  uses the standard library only), checks that each one is in
  `docs/pdf/` of the tagged commit and only then copies them to `dist/`.
  One missing PDF stops the job before any file is copied, so the
  release attaches no partial set. `SHA256SUMS-linux` lists them with
  the Linux packages, as the item asks; no third checksum file is made.
  The attach job counts them against the same list, attests them with
  the other files (Sigstore build provenance), attaches them and counts
  them before it publishes. **Why:** one list of documents, in one
  place; the checksums go to the file users already check.
- **Decision PDF-25: the first release is the test release.** The item
  asks for a dry run by hand (`workflow_dispatch` without publish). The
  workflow's dispatch needs an existing tag and replaces the files of
  that tag's release, so a dry run on a published release would change
  its files. A backlog run makes no tag by hand. Thus the run tests the
  step with bash in `tests/test_release_workflow.py` (every listed PDF
  copied byte for byte; one missing PDF stops the step), and the next
  release made by the tag workflow is the test release that shows the
  PDFs and their checksums. **Why:** no published release changes for a
  test.

## PDF editions with each release, REL-PDF-02: the release check and notes (2026-12-07)

The backlog item REL-PDF-02 (decisions PDF-23 and PDF-24).

- **Decision PDF-26: the release check counts the PDFs in `docs/pdf/`.**
  `packaging/release_check.py` runs before the tag, when the release
  does not exist yet. So it checks the commit to tag: each PDF that
  `scripts/build_pdf_docs.py` names must be in `docs/pdf/` and not
  empty. A missing or empty one fails the check and is named. It reads
  the list from `build_pdf_docs.py` itself (standard library only), so
  the list is kept in one place. The test trees of
  `tests/test_release_check.py` now hold the 22 files, and the ready
  commit passes six checks, not five. **Why:** the release workflow
  stops on a missing PDF (PDF-24); the check finds it before the tag.
- **Decision PDF-27: the release notes list the PDFs in one download
  row.** `packaging/release_notes.py` adds the row "Documents: 22 PDF
  editions, from the User Manual to the ECSS documents" with each file
  name and the total size, and the checksum row says that
  `SHA256SUMS-linux` also covers the PDFs. Notes of a folder without
  PDFs do not change. **Why:** one row keeps the downloads table short;
  each name is still there to find.
- **Decision PDF-28: 33 files.** A release now has 33 files: the eleven
  of 2.20.0 and the 22 PDF editions. `docs/developer/releasing.md`
  section 6 and the release procedure of `CLAUDE.md` count 33.

## PDF editions in the installers, not in the release (2026-12-09)

The owner's decision of 2026-12-09: "the PDF files should not be in the
asset of the releases, its enough if they are packaged and made available
with the installers." It replaces the attachment of decisions PDF-23,
PDF-24, PDF-27 and PDF-28.

- **Decision PDF-29: the installers carry the PDFs; the release attaches
  none.** `packaging/build_deb.sh` copies the 22 PDF editions of
  `docs/pdf/` into `/usr/share/doc/spacemissionstudio/pdf/`;
  `packaging/windows/spacemissionstudio.iss` installs them into
  `{app}\docs`, with a Start Menu shortcut to that folder. The new
  `packaging/pdf_editions.py` (standard library only) lists, copies and
  checks them by `scripts/build_pdf_docs.py --list`. The release
  workflow checks the .deb and the installed setup: a missing PDF, or one
  that differs from `docs/pdf/`, stops the release. The attach job fails
  when a PDF is among the release files. A release has 11 files again;
  `SHA256SUMS-linux` lists no PDF; the release notes name the PDFs under
  "What the installers contain". Help › PDF Documents opens the installed
  folder; where there is none (a source checkout, a wheel) the command is
  off, with the reason. The wheel and the sdist do not change. **Why:**
  the owner's decision; one list in one place; a wheel without 33 MB of
  PDFs; the checks keep "no partial set" (PDF-24) for the installers.

## The project file, PROJ-01: the export engine (2026-12-07)

The backlog item PROJ-01. The owner asked for the project file on
2026-11-29 and confirmed its defaults on 2026-11-30: the extension
`.smsproj`, the results off by default, the scenarios of one folder.
`spacemissionstudio/project_file.py` writes it; the command line
(PROJ-03), the import (PROJ-02) and the app (PROJ-04) come later.

- **Decision PROJ-1: a scenario is a `*.json` file of the folder that
  opens.** The export takes the `*.json` files of the folder itself, not
  of its subfolders, sorted by name, and keeps each one that
  `load_scenario` opens. A file that does not open (another JSON file, a
  scenario whose configuration is not found) is skipped, and the report
  names it with the reason. A folder without a scenario is refused.
  **Why:** a folder is what Open and Save As show; a subfolder can hold
  meshes and runs that are not scenarios.
- **Decision PROJ-2: the archive mirrors the folder, by Save As's copy
  rules.** Each scenario is stored at its name, byte for byte as on
  disk. The files it names relative to its folder go to the same
  relative place, by `scenario_files.plan_copy` (decision SAF-1): a
  built-in template's own file (template 43's `../meshes/...`) goes to
  `meshes/...`, and only then is the archived scenario written again,
  with that path (`"rewritten": true` in the manifest). Any other file
  (an absolute path, a space-weather or MSFC file read from the working
  folder) goes to `external/<n>/<name>`, and its manifest entry keeps
  the reference it stands for; the import (PROJ-02) points the scenario
  at it. A file named twice is stored once. A file that is not found is
  listed under `missing`. **Why:** the same list and rules as Save As and
  the reproduction bundle, as the item asks; a scenario that is not
  rewritten keeps its SHA-256 and its change history stays true.
- **Decision PROJ-3: the settings are the project configuration files.**
  "The settings the work needs" are the YAML configuration files the
  scenarios name (`config_file`), which change the computation. They are
  in the archive with the other files. The app's own preferences (the
  theme, the author's name, the window) stay out. **Why:** they do not
  change a result, and the author's name is personal.
- **Decision PROJ-4: the manifest, schema version 1.** `manifest.json`
  is the first member of the ZIP. It holds `format`
  (`"spacemissionstudio-project"`), `schema_version` 1, the app version,
  the scenario schema version, the time (UTC), the folder's name, each
  scenario (file, name, the schema version of the file, its history
  file, its results), each file (path, role, scenario, reference, size,
  SHA-256), the missing references, `results_included`, the loaded
  plugins (name, distribution, version) and the reference data. The
  installed reference data is not copied; its record is the SHA-256 of
  the sorted lines `kind<TAB>name<TAB>sha256` of each file of the
  Reference data inventory that has a SHA-256, with the number of
  files. **Why:** the import checks each file before it opens one, and
  can say which plugin or reference data differs.
- **Decision PROJ-5: the results are the last saved run of each
  scenario.** With `include_results`, the export adds the newest
  finished run of the run store (`engine.run_store`) whose scenario has
  the scenario's name: its `run.json` and `series.npz` under
  `results/<scenario>/`. Off by default. **Why:** the run store is where
  the app keeps finished runs; a cancelled run is no result.
- **Decision PROJ-6: no half file.** The archive is written to a hidden
  `.name.smsproj.partial` beside the target and renamed into place; a
  failure removes it. The reproduction bundle's code is not changed: the
  export uses the same shared functions of `scenario_files.py`
  (`references`, `plan_copy`, `sha256`) that the bundle uses. **Why:** a
  crash must not leave a file that looks like a project.

## The project file, PROJ-02: the import engine (2026-12-07)

The backlog item PROJ-02. `project_file.import_project` reads a
`.smsproj` (PROJ-01) into a folder.

- **Decision PROJ-7: the import's limits.** The archive at most 4 GiB;
  at most 20 000 entries; one entry at most 2 GiB and all at most
  8 GiB once uncompressed; an entry over 1 MiB may expand at most 1000
  times; the manifest at most 50 MiB. An entry name must be a plain
  relative path: no absolute path, drive, `\`, `.` or `..` part, no
  link, no two names that differ only in case. Each limit names the
  entry that breaks it. **Why:** the run store keeps at most 2 GiB of
  runs, so a real project is far below them; the IDM import
  (`idm/archive.py`) limits its archive the same way.
- **Decision PROJ-8: every check passes before a file lands.** The
  import extracts each listed entry to a hidden staging folder inside
  the target folder, checks its size and SHA-256 against the manifest
  while it reads it, refuses an entry that the manifest does not list
  (and a listed one that is absent), refuses a project of a newer
  schema version, refuses a target folder that already holds a
  different file of the archive, and opens each scenario. Only then are
  the files moved into the folder. Any refusal leaves the folder as it
  was. **Why:** "every SHA-256 checked before anything opens".
- **Decision PROJ-9: a file from outside the folder is found again.**
  A scenario whose file went to `external/` (PROJ-2) is written again
  with that path: relative to the folder for a mesh or a configuration,
  absolute for a space-weather or MSFC file (they are read from the
  working folder). The report lists each change. A scenario without
  such a file is written byte for byte as exported. **Why:** the
  scenario must open where the project lands; its other values do not
  change.
- **Decision PROJ-10: an older scenario is migrated as Open does.**
  The import does not write a migrated file: it opens each scenario with
  `load_scenario`, which migrates in memory, and the report names each
  scenario of an older schema version. The next save writes the new
  version, as after Open. **Why:** the file and its history stay as
  exported until the user saves.
- **Decision PROJ-11: the report, and no script runs.** The report
  names each plugin of the project that is not installed here or has
  another version, reference data whose SHA-256 differs, the references
  that were missing at the export, and each scenario with a
  `script_block`. The import runs nothing; a script block still needs
  consent when the scenario runs. **Why:** the user sees what can make
  a result differ before a run.

## Trace every number, slices TR-R1a-11 to TR-R1a-17: the Trace panel and the action (2026-12-07)

Design `docs/developer/transparency-design.md` sections 5.4 and 7.

- **Decision TR-24: the source is part of the value sheet, on its own
  line.** `ValueSheet.set_rows` takes a source and an action widget per
  row. The source goes on the line under its row, across the sheet. The
  action (**Open** or **Go to**) goes at the end of the row. The Trace
  panel's inputs and intermediates are two such sheets. The name holds
  the symbol ("delta-V (dV)"); the unit has no brackets. A fourth column
  does not fit the dock: at 320 px, the name, the value, the unit and the
  button leave no room for the source (the reason of TR-22). The header
  (kind, model, code), the data files and the lineage wrap their text
  values, so that a long module name does not push the panel sideways.
  The panel's side margins are 8 px. The notes are a `NoteList`.
  **Why:** the design's "a `ValueSheet` with a source column", read in a
  narrow dock.
- **Decision TR-25: the model pages are in the package; Help opens them
  at the anchor.** `scripts/sync_help.py` copies `docs/models/*.md` to
  `spacemissionstudio/help/models/` (21 pages, about 270 KB), as it
  copies the User Manual. **Open model page** opens the catalogue
  entry's page in a Help window, at its heading. A link to another model
  page opens that page. An installation without the page says so in the
  status bar. **Why:** the app works offline, and the catalogue already
  names each page and anchor (decision TR-9).
- **Decision TR-26: each source opens what it names, the field at its
  widget.** **Go to** on a field opens its page in the Scenario area.
  The forms' own `field_widget` finds the widget, as for the Problems
  panel (U-12), and the widget gets the focus.
  `problem_location.locate_field` reads the path: a field of the
  scenario, of the Environment page, of a spacecraft or of a ground
  station. A field that a trace names from its spacecraft (`dry_mass_kg`)
  is of the spacecraft that the explanation names ("Budget: sat-1").
  Without a name, it is of the first spacecraft. A field of the
  spacecraft's budgets opens the Budgets area. A field without a widget
  of its own shows its page, and the status bar names it. A constant
  opens the table of the constants page in Help
  (`docs/models/constants.md#the-set`). A data file opens the Reference
  data window at its row: the file of that name ("spice:de430.bsp"),
  else the first file of its kind (`reference_data.file_of_key`). If
  the inventory is still read, the row is selected when it shows. The
  field paths (TR-R1a-18, TR-R1a-19) can later replace `field_widget`;
  the window's slot stays the same. A `run_input` ref is for the Monte
  Carlo traces of R1b. **Why:** every ref kind of R1a opens, with code
  that the Problems panel already tests.
- **Decision TR-27: Export... writes the record that Copy JSON copies.**
  The file is `Trace.to_dict()`, with the series' lineage under
  `lineage` for a value of a series. It is JSON with an indent of 2,
  written by a worker; a toast says where. The name offered is
  `trace_<quantity>.json`. It is not in Reports › Exports: that list
  holds the run's exports, and a trace is one number's. **Back** moved
  to the top of the panel, beside the title of the explanation. It shows
  only when there is a number to go back to. Thus Copy, Copy JSON and
  Export... fit the dock's 320 px. **Why:** one record in both places,
  and the design's buttons without a wider dock.
- **Decision TR-28: the icon is painted on the widget, and the first use
  shows the Inspector.** `trace_affordance.install` puts a 16 px Lucide
  `calculator` icon in the top right corner of the widget, 4 px in. It
  shows while the pointer is over the widget or the widget has the
  focus, and hides otherwise. A click on it is the action. The icon
  paints itself each time (as the `NoteList` marks do), so it follows a
  theme switch, and a style sheet does not pad it. It takes no focus,
  so the Tab order does not change. A table gets no icon: the icon of a
  whole table says nothing about a cell. The Overview cards' tooltip is
  "Click: how this was computed" (design section 7); one test quotes it
  (`docs/ui/TEST_CHANGES.md`). The first "How was this computed?" of a
  window shows the Inspector too, with the Calculation panel raised
  beside it; later uses leave the Inspector as the user set it. **Why:**
  the design's "a quiet visible sign" and its rule for a narrow window
  (UI-06).
- **Decision TR-29: the action on each number of the budget, End of
  Life, the Dashboard and the Timeline.** Each number with a trace gets
  `install`. A row of the budget's table and of the Timeline's table
  explains the selected row (the table's view has the action, without
  an icon). Under the budget, the propellant total, the dry mass, the
  efficiency and the iterations open their traces; the total delta-V
  and the specific impulse have none (the budget's set of traces is
  fixed, and a test of the records checks it). On End of Life, each
  tile and each rule's badge opens its trace; the tiles take the focus,
  so `Ctrl+Shift+I` reaches them. On the Dashboard, the link figures,
  the link status and the power figures open their traces. The pointing
  error, the slant range, the mode and the visibility open the trace of
  the sample shown (`engine.point_trace`) with the series' lineage. The
  sim time and the tracking word have none: one is the time of the
  sample, the other a word for the pointing error, which has its trace.
  A label gets no icon: on a small label it would cover the digits.
  Each **Show calculation** button stays as a second way. **Why:** one
  action on every number that has a trace; the coverage test
  (TR-R1a-17) lists the others with these reasons.
- **Decision TR-30: on a plot, "Why this value?" in its context menu and
  the lineage in its mode bar.** The plots' web view has **Why this
  value?** as its context menu: the trace of the selected plot's series
  at the time cursor, which a click on a point sets. The column is the
  readout's row when it belongs to that series, else the first; a
  stepped or wrapping series holds its last sample, as on the readout.
  The menu replaces the web view's own (Back, Reload), which the plots
  do not need. The plot title's icon is a button of Plotly's mode bar,
  which shows on hover at the title's right: the Lucide `calculator`
  icon in the theme's secondary text colour, tooltip "How was this
  series made?". Its click sends a "lineage" message through the page
  title, as the clicks do. It opens a trace of kind `series`: the number
  of samples, the first and the last sample (refs to the series), where
  the series was recorded, and the lineage. **Why:** the plots are one
  web page; the mode bar is Plotly's own place for a plot's tools, and
  it shows only on hover ("calm by default").
- **Decision TR-31: the coverage test finds the numbers itself.**
  `tests/gui/test_trace_affordance.py` has `CLAIMS`, one entry for each
  page of R1a's scope that shows computed numbers: Results › Overview,
  the Propellant budget, End of Life, the Dashboard, the Timeline and
  the Plots. The test shows each page with a result and finds each
  visible label whose text starts with a number. Each one must have the
  action (itself or a widget that holds it) and give an explanation, or
  be in `NOT_TRACED` with a reason. The tables and the plots, which
  hold no number labels, are named in `CLAIMS` and must have the action.
  An entry of `NOT_TRACED` that the page no longer shows, or that has
  the action now, fails the test. Four numbers have a reason: the
  budget's total delta-V and specific impulse, the Dashboard's sim time
  and the Timeline's count of events. **Why:** a number added to a page
  later fails the test until it has the action or a reason, as
  `test_field_editability.py` does for the fields.
- **Decision TR-32: field paths are tags with scopes.**
  `gui/field_paths.py` keeps a widget's path in a dynamic property.
  `tag(widget, path)` marks a widget that edits a field;
  `scope(widget, path)` marks a container that holds one record or dict
  (`spacecraft[0]`, `sensors[1]`, `params`). `path_of(widget)` joins the
  scopes of the ancestors and the widget's own tag; the line edit of a
  spin box gives the spin box's path. A path is written as the JSON is
  read: keys with dots, list indices in brackets, the keys of a
  `params` dict as keys (`sensors[0].params.nHat_B[2]`). `ParamForm`
  is a scope at the dict that it edits (`params`, `fsw_params`,
  `control_params`), tags each row's value and its tick with the key,
  the boxes of a vector with `[0]` to `[2]`, and the Advanced box with
  the dict itself. `InlineForm` makes the form of row `n` a scope at
  `<list>[n]`. **Why:** a form that is built again for another row or
  another kind gets the right paths without a register to update, and
  a form placed in a page later gets the page's scope for free. The
  scope of a spacecraft and of the other hand-made forms comes with
  TR-R1a-19; until then a generic form's path is relative to its list,
  and `tests/gui/test_field_paths.py` matches it to the end of the
  changed field.
- **Decision TR-33: the Scenario editor's forms first; three areas in
  TR-R1a-19b.** Each hand-made form has a table of its widget
  attributes and their fields (`_FIELD_PATHS` of the spacecraft form;
  the existing `_FIELD_WIDGETS` and `_FIELDS` tables of the station,
  environment, scenario, Monte Carlo and propellant budget forms) and
  `field_paths.tag_fields` applies it; the spacecraft form applies it
  again after each section it builds. A widget whose field depends on
  another choice is tagged again on that choice (the anomaly's box, a
  requirement's limit). The Scenario editor makes each spacecraft and
  station page the scope `spacecraft[i]` or `ground_stations[i]`; a
  device or Monte Carlo list is the scope of its list, its Add and
  Remove are tagged with the list itself, and `InlineForm` adds `[n]`.
  The generic `RecordForm` of Operations tags each row with its key, and
  each thermal `RecordTable` is tagged with its list. Two rules make
  this fit: only scopes make a path's prefix (a checkable group is the
  optional record's field and holds that record's fields), and a scope
  asked for its own path gives the record's path. The test accepts a
  change to other fields of the same record (a kind resets its
  parameters), the record itself (an optional field's tick adds it), and
  two couplings by name (a reaction wheel's bias row; a renamed
  activity type). The 3D model editor, the Budgets area and the mission
  sequence editor hold about 150 more fields; they are slice
  TR-R1a-19b, and `LATER` in `tests/gui/test_field_paths.py` names
  their nine pages. **Why:** the Inspector of TR-R1a-20 needs the
  spacecraft's fields first, and the three areas are separate windows
  or pages with their own builders; one slice would have held them all
  for about twice its estimate.
- **Decision TR-34: the Inspector's field sheet.** `schema/fields.py`
  gets `parse_path` and `field_at(path, root)`: the record class that
  holds the field, its `FieldInfo`, a `params` key, a vector's index and
  the unit (`unit_of`: the "[unit]" of the help, else the field name's
  ending, as `tests/field_probe.py` reads it). For a widget with a path,
  the Inspector shows a `ValueSheet` "Scenario field" with Field, Value,
  Default, Allowed, Help and Docs, units in their column; it hides its
  own Value, Allowed and Help rows, and keeps the Field row. The value
  is the box's text without its suffix. A `params` key has no default in
  the schema; its help is the form's tooltip. The docs page is the
  record's section of the generated field reference
  (`compliance/docs/ICD_scenario_fields.md`), named as text. A path
  that the scenario does not resolve is tried from a spacecraft: a
  spacecraft dialog outside the Scenario editor gives paths from its
  record. **Why:** `field_help.json` and the field reference already hold
  the facts; the sheet follows design rule 4 (a value per row with its
  unit), and the Help viewer bundles the User Manual and the model pages
  but not the ICD, so a link would open nothing.
- **Decision TR-35: the Inspector's source chain.**
  `history.source_chain(scenario, path, entries)` gives (step, text)
  rows, oldest first: Origin (the `PresetRecord` that holds the value,
  else the `ImportRecord`, else the scenario file), Edited (the newest
  `edit` or `override` entry of the change history for the value), Computed
  or Overridden (its `ValueMark`) and Part of (the spacecraft or
  station). `schema.scenario.named_value_path` turns a form's path (items
  by index) into the marks' and the history's path (items by name). The
  window gives the Inspector the scenario as edited and the history of
  its file through a provider that holds the window by a weak reference;
  the Inspector reads it after the focus event, not inside it. A project
  parameter is not a source of a scenario field (the parameters are the
  models' own, on Scenario › Assumptions), so the chain has no such
  step, and a template is "the scenario file": a scenario does not
  record the template it came from. **Why:** each source is already a
  record of the scenario or of its history; a strong reference to the
  window from its own panel kept a closed window alive and crashed
  `tests/gui/test_workspace.py`.
- **Decision TR-36: the Inspector's short trace.** For a selected
  widget that is not a form field, the Inspector asks the nearest widget
  with the action (`trace_affordance.owner_of`) for its explanation. With
  one, it shows a value sheet titled with the quantity: Value (with the
  unit), Equation, then the inputs as the Trace panel's rows
  (`calculation_panel.quantity_row`), and a note naming `Ctrl+Shift+I`
  for the full trace. Without one, it keeps its empty state. **Why:** the
  provider of the action is the one source of a number's trace; the
  sources, lineage, intermediates and notes stay in the Trace panel, the
  full view.
- **Decision TR-37: trace.json, format 1.** `engine/trace_export.py`
  writes one JSON object: `trace_format` 1, the run summary's `figures`
  (key, label, unit, value, the trace record of version 2 and the
  related traces), the `lineage` of every series by name, and the
  catalogue entries that the traces name (`equations.used`). Its JSON
  schema is the module's `SCHEMA`; `problems` checks a record against
  the keywords the schema uses, so no validator package is added. A
  non-finite number is written as null. `run --out-dir` writes it after
  the events (it counts as a file of this run); `reproduction.export_bundle`
  writes it as the app's bundle; `run_store.save` writes it in the run's
  folder (a failure there is logged and the run is saved without it),
  and `load_result` sets the result's lineage from it. A folder without
  the file gives no lineage: the views make it again from the series'
  names, as before, else say "not recorded". The golden files are not
  changed: they hold the engine's outputs, not the run folder's file
  list. A project file with results takes every file of the run's
  folder, so it holds `trace.json` too; `tests/test_project_file.py`
  lists it among the run's files (ICD 5.3.1.4 says so). **Why:** the
  design's section 5.5; one record of the figures, the series and the
  equations lets a reader check a run without the app.
- **Decision TR-38: trace.json from the app.** **Export all** writes
  `trace.json` in its worker, after the CSV files and before
  `provenance.json` (which stays the last file, as a test waits for
  it), with the run's events, as `run --out-dir` does. The app's run
  save is the run store's (`run_history` calls `run_store.save`, which
  writes it since TR-R1a-23) and the bundle is
  `reproduction.export_bundle`'s, so `gui/run_worker.py` does not
  change. The Exports page's rows of Export all and the bundle name the
  file. `tests/gui/test_plot_workspace.py`'s Export all test lists one
  more file (`docs/ui/TEST_CHANGES.md`). **Why:** one writer for the
  file; the app's exports hold what the command line's run folder holds.
- **Decision TR-39: the calculation report.** `engine/trace_report.py`
  turns the `trace.json` record (`trace_export.build`) into a list of
  blocks (headings, paragraphs, the equation as code, tables) and
  renders it twice: Markdown, and one HTML page with an inline style
  sheet, no script and no reference to fetch. It holds the run's
  versions, then per figure the value, the equation, its catalogue entry
  and model page, the reference, the model, the inputs and
  intermediates (name, symbol, value, unit, source) and the notes, then
  the lineage table. `run --out-dir DIR --explain` writes both files
  (the `--explain` text is printed as before); the Exports page has a
  **Calculation report...** button for the run the window shows, which
  writes in a worker and logs the export (a new row of the table). The
  report is not a PDF: the app has no PDF writer, and the HTML prints.
  **Why:** one source (the record) for the file and the report keeps
  them equal; Markdown suits a repository, HTML a reviewer.
- **Decision TR-40: discoverability, names and the help page.** The
  dock's title and the View command's label are "Trace" (decision
  TR-22); the command id `view.calculation` and the dock's object name
  `calculationDock` stay, so a saved layout and the shortcuts keep
  working. View › Trace takes the palette words "calculation", "why",
  "equation", "source" and "provenance"; How Was This Computed? had
  them (TR-21). The help page is a model page,
  `docs/models/how-spacemissionstudio-computes.md`, so `sync_help.py`
  bundles it with the others and the Help window opens it as it opens a
  model page; **Help › How SpaceMissionStudio Computes**
  (`help.how_computes`) opens it with its own title. The User Manual,
  the model pages and the feature-access page say "Trace panel". Two
  GUI tests reach the panel by its new name (`docs/ui/TEST_CHANGES.md`).
  **Why:** one place for help pages; the panel's name says what it
  shows.
- **Decision TR-41: first use of the trace.** The Mission guide's
  steps end with "6. Trace" (badge "After a run"); its text names the
  Run length card of Results › Overview, which every run has, with the
  open scenario's own duration in hours, so the step changes with the
  scenario and no template's description changes (design section 9:
  their hashes stay). Each label stays within 160 characters. After a
  run the window shows one toast with the design's words, once per user:
  `tips/trace_tip_shown` in `~/.spacemissionstudio/settings.ini`
  (`settings_page.trace_tip_shown`). Settings › Appearance has a
  **Tips** check box that shows it again after the next run. **Why:**
  the run length is the one number every run shows; a setting per user,
  not per scenario, as the design asks.
- **Decision TR-42: the documents of R1a.** The how-to is
  `docs/user-manual/trace-a-number.md`, listed in the how-to index and
  in `tests/test_writing_style.py` (with the help page of TR-R1a-26).
  The User Manual's section 7 ends with "Trace a number", which links to
  it. The feature-access page has four more rows (the field sheet, the
  source sheet, the calculation report, `trace.json`). The definition of
  done's walkthrough says how R1a opens each output and has three more
  rows (a plot point, a scenario field, the whole run). The catalogue's
  model-page anchors needed no change: R1a-18 to -28 add no catalogue
  entry, and `tests/test_equations.py` passes. The timing with testers
  of design section 5.6 is human action H14 in
  `compliance/human_actions.md`. With TR-R1a-28, R1a is done except
  TR-R1a-19b (decision TR-33). **Why:** one task page for the user; the
  records that list features and checks say what R1a added.
- **Decision TR-43: field paths of the model editor, the Budgets area
  and the sequence.** The mission sequence's step form has a table
  (`_STEP_FIELDS`: `kind`, `label` and the `params` keys of each kind);
  the form shown is the scope of its step's path
  (`mission_sequence[2].children[0]`), and the step tree and its buttons
  edit `mission_sequence`. The Budgets area is the scope
  `spacecraft[i].budgets` of the spacecraft it shows; each
  `EditableTable` is tagged with its list (the power settings with the
  section itself, as they mix its own fields), and each empty state's
  button with what it adds. The 3D model editor's paths are the
  spacecraft's, as its OK applies them (`model.parts[0].mass_kg`,
  `sensors[1].mount.part`, `rf_link.antenna_mount.part`): the part form
  is tagged from its `part_widgets`, the equipment form is the scope of
  the row's record with its mount's fields under `mount` (or
  `antenna_mount`), the material form the scope of the material picked.
  The test remembers each widget's path when it finds it, as a form
  that its edit rebuilds (a part's name) loses the widget, and accepts
  two more couplings by name (a renamed material, a renamed part).
  `LATER` is empty: every field that `test_field_editability.py`
  reaches has a tag. **Why:** the same rules as TR-33, so one test covers
  every form.

## The project file, PROJ-03: the command line and the ICD (2026-12-07)

The backlog item PROJ-03.

- **Decision PROJ-12: one command with two actions.** `spacemissionstudio
  project export FOLDER [--out FILE] [--results]` and `project import
  FILE FOLDER`, as `plan` has its actions. Export writes
  `FOLDER/<folder name>.smsproj` by default. A scenario left out and a
  file not found are warnings on standard error; the summary line goes
  to standard output. Import prints each scenario written again with a
  new path, and each note of the report as `NOTE:`. A refusal
  (`ProjectFileError`) is an input error: `ERROR:` and exit status 1,
  nothing written. **Why:** the exit statuses of ICD-02; the notes need
  no action, so they do not change the status.
- **Decision PROJ-13: the file is a part of ICD-01.** The ICD describes
  the project file in a new section 5.3.1.4, beside the scenario file
  and the project configuration it carries, not as a new interface
  ICD-13. The interface summary names it, 5.3.2 lists `project`, and
  section 6 names `tests/test_project_file.py` as evidence. The change
  record gets its row with the release. **Why:** a project file holds
  scenario files and their configuration; a new interface would need a
  new SRS requirement that no one asked for.

## The project file, PROJ-04: in the app (2026-12-07)

The backlog item PROJ-04. File › Export Project... and File › Import
Project... (`gui/project_file_dialogs.py`, `gui/main_window.py`).

- **Decision PROJ-14: a small dialog for the export, two file dialogs
  for the import.** Export Project... opens one dialog with the folder,
  the project file and the check box **Include the last run of each
  scenario** (off, as the owner chose on 2026-11-30). The file follows
  the folder (`<folder>/<folder name>.smsproj`, as `project export`)
  until the user chooses one. Import Project... asks for the file, then
  for the folder; no dialog of its own. Both start at the open
  scenario's folder, else the home folder. Neither has a shortcut: they
  are not frequent. **Why:** the fewest windows that give every choice
  of the command line.
- **Decision PROJ-15: the progress strip, and Cancel for the export
  only.** Both run in a worker (`ProjectJob`) with the run's progress
  strip, so no run starts during them, and the window does not close
  during them. The export reports each scenario and stops before the
  next one on Cancel (`Esc`); the engine then writes no file (its
  archive is written only at the end, PROJ-6). The import is not
  cancelled: it checks every file before it moves them in one step
  (PROJ-8), and a stop during the move would leave half a project.
  **Why:** a cancel must leave the disk as it was.
- **Decision PROJ-16: the import's report is a window, not modal.**
  **Project imported** shows the file, the folder and the counts as a
  value sheet, the scenarios, then **Needs a look** as a `NoteList`
  (`ImportReport.notes()`, the lines `project import` prints as NOTE)
  and the files from outside the folder that now sit in it. **Open
  Scenario...** starts the Open dialog in the folder. A toast says the
  count. **Why:** the notes are findings to read and keep in view; a
  toast is too short and a modal box blocks the window.
- **Decision PROJ-17: an export's left-out files go to the Log.** The
  toast gives the counts and how many files were left out (a warning
  then); the Log names each one, as the command line's WARNING lines
  do. **Why:** a toast holds one line.

## Pointing budget, scope C, PEB-C1: the spike and the absolute error from a run (2026-12-07)

The backlog item PEB-C1 (design `docs/developer/pointing-error-budget-design.md`,
option C). The spike read which attitude error series a run records and
how a requirement gives its windows. No run, no template result and no
golden file changes.

- **Decision PE-27: the series (spike finding).** A run records the
  angle of the attitude error in two series only:
  `<sc>.plan.pointing_error_deg` (the Mission Plan's executor) and
  `<sc>.comms_pointing.pointing_error_deg` (comms pointing). Each is
  4 atan(|sigma_BR|) in degrees: the whole rotation between the
  reference and the attitude that the flight software estimates. The
  engine reads the plan's series first, then the comms pointing's. A
  spacecraft that flies only an FSW guidance mode records its attitude
  (`attitude_sigma_BN`) but not its reference or its guidance error, so
  it gets "not measured" with a note. **Why:** every series of a run is
  in the golden fingerprints; a new series would change the golden files
  of the attitude templates, which needs the owner. The series is the
  flight software's view: with navigation noise it differs from the true
  error by the knowledge error; with ideal navigation it is the
  performance error.
- **Decision PE-28: the windows (spike finding).** A requirement gives
  its windows as lengths only: `window_s` (the observation period) and
  `stability_s` (the window of a relative index). It gives no start
  time. Its `modes` name system modes of the power budget, which a run
  does not record. So a measured index uses the whole recorded series,
  slews included, and the modes do not select times. **Why:** nothing
  ties a budget system mode to a time of a run; an invented mapping
  could hide a slew.
- **Decision PE-29: one angle for every axis.** The series is the angle
  of the whole error. About one body axis, and across the line of sight,
  the error is at most this angle. The measured value is therefore an
  upper bound for a per-axis or a half-cone requirement, and a note says
  so. **Why:** the run has no per-axis error; a bound is the honest use
  of the angle.
- **Decision PE-30: the value at the probability.** The measured
  absolute error (APE) is the smallest recorded sample that at least the
  requirement's probability of the samples do not exceed
  (`sample_quantile`; no interpolation, so it is a recorded value). Each
  sample has the same weight. **Why:** the recorders sample at a fixed
  interval, so a sample stands for the same time; the value is one the
  run really had. Hand case: 1 to 1000 arcsec at 0.9973 gives 998 arcsec.
- **Decision PE-31: one run is the temporal view.** The measured value
  is the temporal one for each interpretation. For "ensemble" and
  "mixed" a note says that the runs of a Monte Carlo batch are needed
  (scope D). **Why:** one run is one member of an ensemble.
- **Decision PE-32: what a run does not measure.** A knowledge
  requirement and the drift and reproducibility indices get the status
  "not measured" with a note; so does a spacecraft without an error
  series. A TBD probability gives "TBD"; a TBD limit gives the value and
  "TBD" status. PEB-C1 measures the absolute index; PEB-C2 adds the
  mean and relative ones. **Why:** the series holds the performance
  error only, and the design's option C names absolute, relative and
  mean.
- **Decision PE-33: beside the budget, not in it.** `measured_indices`
  gives each requirement's measured value with the budget's value at
  the same probability, and its own margin and status against the limit.
  The budget's sum does not change. **Why:** the design shows the
  measured indices "next to the budget's value"; the two answer
  different questions (what the contributors allow, what one run did).

## Pointing budget, scope C, PEB-C2: the mean and relative errors from a run (2026-12-07)

The backlog item PEB-C2. It adds the mean (MPE) and relative (RPE)
performance errors to the indices measured from a run (PE-27 to PE-33).
No run, no template result and no golden file changes.

- **Decision PE-34: the windows.** The windows are consecutive, from the
  first sample, each of the requirement's window length. Each sample
  stands for the series' typical step (the median time between samples),
  so 100 samples 1 s apart cover 100 s. Only full windows count; a last
  part window is left out. A run shorter than one window gives "not
  measured" with a note; a window that is TBD gives "TBD". **Why:** a
  requirement has no start time (PE-28); consecutive windows use each
  sample once, and a part window would give a mean of fewer samples than
  the requirement means.
- **Decision PE-35: the values at the probability.** MPE: the sample
  quantile (PE-30) of the window means. RPE: the sample quantile of the
  distances of all samples from the mean of their window. The relative
  window is the stability time when it is given, else the observation
  period, as in the budget (`Requirement.window_for`). **Why:** the
  design's definitions (mean: the average over the observation period;
  relative: the error minus the mean of its window), at the
  requirement's probability over time.
- **Decision PE-36: what the angle allows.** The mean of the angle is at
  least the angle of the mean error, so the measured MPE is an upper
  bound, as the APE (PE-29). The relative error from the angle is not a
  bound: an error that turns in direction at the same angle shows no
  relative error. The note of a measured RPE says so. **Why:** a number
  shown beside a budget must not claim more than it is; a per-axis series
  needs the owner (PE-27).

## Pointing budget, scope C, PEB-C3: in the app and the records (2026-12-07)

The backlog item PEB-C3. Scope C is done with it; scope D stays in
"Later". No run, no template result and no golden file changes.

- **Decision PE-37: where the measured errors show.**
  - **Budgets › Pointing**: a **Measured from Run N** table under the
    result, one row per requirement: probability, samples, windows, the
    budget's value, the measured value, the limit, the margin and the
    status (an icon and a word; "not measured" has the standby icon).
    The notes are the status tooltip. It follows the last finished run
    of the window, as the propellant budget does. It is computed with the
    budget, on the GUI thread, in the event after a change (under 50 ms
    in the test). Before a run, its empty state says what records the
    error. The page's minimum height is 1040 px (was 880 px), so the four
    tables keep a useful height; the page scrolls.
  - **`budgets --pointing --run N [--store DIR]`**: the same table for
    saved run N of the run store, after the budget; with `--csv`, after
    a blank row. `--run` without `--pointing`, or a run not in the store,
    is an input error (exit status 1). Without `--run` the output is the
    same as before.
  - **Why:** the design shows the indices "next to the budget's value";
    the run store is how `compare` reads a saved run; a run is not
    started from the `budgets` command, which needs no Basilisk.

## NASA MSFC's December 2026 prediction, SW-01 (2026-12-07)

The owner decided on 2026-12-07 to adopt NASA MSFC's December 2026
solar-cycle prediction and to close SRelD K-55.

- **Decision SW-1: the December 2026 issue is the bundled prediction.**
  `dec2026f10-prd.txt` replaces `nov2026f10-prd.txt` in
  `spacemissionstudio/data/spaceweather/`, in `MSFC_BUNDLED_PATH`, in
  the package data, in the licence inventory and in the notices. The
  golden files that it moves were rewritten with
  `scripts/update_golden_outputs.py --write`, only for the 27 templates
  whose comparison found a difference (`docs/changes.md`). **Why:** the
  newest issue is the best real data for drag after CelesTrak's daily
  forecast, as ESA's AD10 (Sec. 5.9) asks; K-33 set the procedure.
- **Decision SW-2: the file is stored as published, with the same
  whitespace changes as before.** LF instead of CRLF, and no trailing
  space on the percentile header, which the pre-commit hooks remove.
  The November issue, downloaded again on the same day and changed the
  same way, is byte for byte the bundled copy. The data folder's README
  records the URL of the issue, the date and two SHA-256 values: the
  file as published and the file as stored. **Why:** anyone can check
  the stored file against NASA's, and a run's provenance already
  records the SHA-256 of the stored file.
- **Decision SW-3: template 45 names the new issue.** Its description
  said "NASA MSFC's prediction of November 2026" and "about 7.5 km" at
  the 50th percentile (now 7.38 km). The generator's text and the
  template now say "December 2026" and "about 7.4 km"; its two scenario
  hashes change (`docs/changes.md`). Template 03, which the generator
  also rewrites with other last digits of three angles, was put back
  as it was: that difference is not part of this change. Template 37's
  description counted 2 of 30 runs over R-DECAY-01's 19 m; with the new
  file 1 run is (estimate 0.033, bound 0.12). Its description and its
  claims test give the new count, and its two hashes change too.
  **Why:** a template must not name a file that the app no longer ships
  or a count that its batch no longer gives.
- **Decision SW-4: the printed examples follow the new file.** The
  lifetime of template 22 in the User Manual is 2047-04-09, 17.27 years
  (it was 2047-04-08, 17.26), and the altitude sweep in
  `examples/README.md` gives 2.67 years at 400 km and 17.27 years at
  550 km. The two tables of the differential-drag example give 20.1 m,
  30 burns and 0.037 m/s compensated, 26.7 m and 57 burns without. The
  test of that example keeps its assertions; only the measured values
  in its docstring change. **Why:** DOC-19, printed output is what the
  commands print now.
- **Decision SW-5: template 33's wheel speeds have the amplified-series
  tolerance.** With the new prediction, one wheel-speed sample of template
  33 was 1.19e-6 of its scale away from the stored output on the Linux CI
  runner, and equal to it on the development machine. The tolerance is
  1e-6 for each other series. Template 33's wheel speeds now have 1e-5,
  as template 27's do since PR #266. A change of 2e-4 is still caught,
  and the test shows it. **Why:** the difference is in the last bits of
  two Linux builds, not in the model; we keep the stored output that the
  generator writes and do not change it by hand.

## The weekly run releases when it moved an item to Done (2026-12-07)

The owner changed the release rule of the unattended backlog run on
2026-12-07, with the 2.21.0 release.

- **Decision REL-1: items left in "Next release" do not stop a release.**
  `CLAUDE.md` said that a run releases "only when `## Next release` is
  empty, this run moved at least one item to `## Done`, and the two
  rules above allow it". The first condition is removed. A run now
  releases when it moved at least one item to `## Done`, no Unreleased
  entry comes from other work, and CI was green on the default branch
  before its first push. The items that it did not reach stay in
  `## Next release` for a later run and a later release. The other rules
  (the items to skip, the stops, no release without done items, no
  release of other work) do not change. **Why:** "Next release" now
  holds 144 items, 135 of them slices of the transparency work (decision
  TR-8), and a weekly run does only a few of them. With the old rule no weekly run
  could release before all of them were done.

## Trace every number, slices TR-R1b-14 to TR-R1b-17: the deep trace (2026-12-07)

Design `docs/developer/transparency-design.md` sections 5.3 item 6 and
9.1. The numbers TR-60 to TR-69 are kept for these slices: the slices
of R1a and R1b in other branches take the numbers after TR-31.

- **Decision TR-60: what the deep trace runs again, and what it
  refuses.** `engine/deep_trace.py: inputs_at(scenario_as_run,
  provenance, series, t_s)` takes the recorded `TimeSeries` itself: it
  holds the sample to compare. The time goes to the nearest sample.
  The run is built with `build(initialize=False)`.
  - Each output message that the snapshot connects to the series'
    module gets a recorder (every task step, in the module's task).
  - Each model gets the seed of the provenance's `rng_seeds`, under the
    key that `seeds.assign_rng_seeds` gives it.
  - A hub's drag and SRP effectors are modules of the task with their
    own inputs. They count as part of the hub. So the atmosphere, the
    wind, the eclipse and the Sun are inputs of the state.
  - The run goes to the sample in 20 parts through `_execute_until`, as
    the run did, with progress and cancel.
  - The sample agrees when each column is within 1e-6 of the series'
    largest magnitude (TR-3, as `reproduction.compare_series`).
  - A series that no Basilisk module writes is refused with the reason.
    A series computed after the run has its point trace. A series that a
    SpaceMissionStudio module logs gets its decision log in R5.
  - A Mission Sequence is refused: its commands change the simulation
    while it runs. A Monte Carlo case is refused: its dispersed values
    are set on the built simulation, not in the scenario as run.

  **Why:** the series and the provenance are what the app holds for a
  run. The recorded seeds make a noisy sensor's sample agree: a test
  changes one seed, and the sample no longer agrees. Templates 01, 07
  and 22 agree to 0.0 on this computer.
- **Decision TR-61: payloads field by field, and the first segment of a
  long run.**
  - The fields of a payload are the attributes of the SWIG object that
    `read()` gives, in alphabetical order. `this`, `thisown` and the
    methods are left out.
  - A field's value comes from the recorder at the sample: the recorder
    has an attribute per field. The run stopped at the sample. So a
    field that the recorder does not give is read from the message, with
    a note.
  - A value that is not a number, a text or a nested list of numbers is
    its `repr`, with a note that names its type.
  - A payload field has no unit in Basilisk's message definitions. The
    deep trace gives none and does not guess one.
  - A long run (`engine.long_run`) is a chain of simulations. A sample
    in its first segment is traced on that segment, built as
    `run_segmented` builds it, with a note. A sample past the end of the
    first segment is refused with the reason (design 9.1). A later
    segment starts from the state carried from the one before, not from
    a build of the scenario as run.

  **Why:** the payload as Basilisk holds it, with no conversion. The
  first segment is the only one that a build of the scenario as run
  gives again.
- **Decision TR-62: Trace inputs at this time, in the Calculation
  panel.** The button is under the lineage of a trace of one recorded
  sample (`point.recorded_sample`) of a Basilisk series. It shows only
  for the run that the window last ran (`CalculationPanel.set_run`,
  with the scenario as run). The sample's value must equal the value in
  that run, else another run is shown and the button stays hidden.
  - `run_worker.DeepTraceWorker` runs the deep trace. A progress bar and
    **Cancel** show beside the button while it runs.
  - The result is a value sheet of the sample: module, time, recorded,
    run again, difference and agreement, in words. Each upstream message
    is a value sheet titled with its name. Its first row is the payload
    type, with the inputs it feeds on the line under it; each field
    follows. A vector
    shows one element per line, a matrix row after row, so that the
    sheet fits the 320 px dock. A field's note is the line under it.
  - A sample that does not agree gets a warning in a `NoteList`. A
    refusal or a cancel is one line of text under the button.
  - **Copy JSON** and **Export...** hold the deep trace under
    `deep_trace`. Another trace shown cancels a deep trace that runs,
    and its result is not shown.

  **Why:** a run opened from disk has no scenario as run in the window
  yet, and a deep trace of the wrong run would mislead. The value check
  costs nothing. A payload has no units, so each field's unit column
  stays empty.

## Monte Carlo phase C, item 2: maneuver execution errors, MC-C1a (2026-12-07)

The second dispersion of C1 by the owner's order (MC-36), the backlog
item MC-C1a. The spike is §6.2 of
[`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md). The
work ran without questions. Schema step 8 to 9. The golden files are
byte-identical.

- **Decision MC-42: the Mission Sequence draws each burn's errors from
  a seed that the batch draws.**
  - Two quantities per spacecraft: `burn_magnitude_error` [%], added to
    the size of the commanded delta-V (`normal`: mean, 1-sigma,
    optional bounds; `uniform`: bounds); `burn_direction_error` [deg],
    the 1-sigma of a normal turn about each of the two axes across the
    commanded direction (`normal` only, spread only, mean 0). They act
    on every executed `maneuver` and `lambert_transfer` of the
    spacecraft. **Why:** the two classic execution errors of an
    impulsive burn (size and pointing); a percentage holds for burns of
    any size. A uniform direction error is not offered: a uniform angle
    about each axis has no physical reason, and a uniform cone needs a
    second parameter.
  - The Controller draws one seed per run and quantity
    (`engine.monte_carlo._BurnErrorSeed`, one `random.randint(0,
    2**32 - 1)`, as Basilisk draws a model's `RNGSeed`) on
    `sim.get_burn_errors_<name>()`. The Mission Sequence draws the
    errors of each burn it executes from NumPy's `default_rng` of that
    seed, in the order of execution (`engine.burn_errors`). **Why:** the
    Controller sets values before the run and cannot reach a command; a
    burn in a `while` runs a number of times that is not known before
    the run. The seed is in `run<N>.json`, so the batch seed draws it
    again and a case run again flies the same errors (tests in
    `tests/test_monte_carlo.py`). Magnitude and direction have their own
    streams: adding a direction error does not change the magnitude
    errors.
  - A Lambert transfer is solved from the true state, then flown with
    the errors. **Why:** the error is of the execution, not of the
    guidance; a guidance error is a navigation error, not built here.
  - A normal magnitude error without bounds is held at -100 % or above.
    Bounds below -100 % and a mean at or below -100 % are refused.
    **Why:** below -100 % the burn turns round, which no thruster does.
  - A burn of zero delta-V stays zero but takes its draws. **Why:** the
    burns after it keep their errors when a burn is set to zero.
  - A plain run, and a batch without a burn error, fly every burn as
    before: `MissionEngine` changes a burn only when
    `service.burn_errors` names its spacecraft. The golden files do not
    change.
- **Decision MC-43: the schema and its checks** (schema 9).
  - Refused, never drawn and ignored (`Scenario.validate`,
    `schema.scenario.burn_error_refusal`; the engine checks again when
    it builds the dispersion): a spacecraft without an enabled burn in
    the Mission Sequence (a burn inside an enabled `if` or `while`
    counts); two errors of one quantity for one spacecraft.
  - Schema step 8 to 9, version only, as the steps to 6, 7 and 8. The 47
    templates change only on their `schema_version` line;
    `tests/data/scenario_hashes.json` is recorded again (94 values);
    `docs/changes.md` says why. A version 9 file does not open in 2.20.0;
    a build at version 8 also refuses the quantities by name. The later
    dispersions of phase C (MC-C1b to MC-C1d) go into the same version 9
    while it is not released. **Why:** one step per release is enough
    for "an older version refuses an unknown quantity"; no file at
    version 9 exists outside this branch.
- **Decision MC-44: where the errors show.**
  - The drawn values of each run are the errors of each burn it
    executed: `<name> burn <n> magnitude error [%]` and `<name> burn <n>
    direction error [deg]` (the angle between the commanded and the
    executed direction), n from 1 in the order of the run. They come
    from the run's retained data (`spacemissionstudio_burn_errors`), not
    from `run<N>.json`, which holds only the seeds. Only a batch with a
    burn error retains the key: Basilisk's data writer makes one file of
    each key, `spacemissionstudio_burn_errors.data`, which is a batch file
    now (`monte_carlo_results.BATCH_FILE_PATTERNS`). A batch without one
    writes the files it wrote before. They reach the batch
    summary, the Runs table and its CSV, the statistics, the sensitivity
    and the report like every drawn value. A run that executed fewer
    burns has no value for the others; a crashed run has none.
    **Why:** a seed means nothing to an engineer; the errors do.
  - GUI (Scenario › Monte Carlo): the two quantities are in the list,
    with their units (% and deg) and help; a burn error the user picks
    starts at no error. The command line and the API list no quantities,
    so they do not change.
  - No template gets the dispersion. **Why:** every golden file stays
    byte-identical. A template can show it later.

## Monte Carlo phase C, item 3: thruster force and misalignment, MC-C1b (2026-12-07)

The third dispersion of C1 (MC-36), the backlog item MC-C1b. The spike
is §6.3 of [`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md).
The work ran without questions. The scenario file stays at version 9
(MC-43). The golden files are byte-identical.

- **Decision MC-45: one force error and one misalignment per thruster.**
  - `thruster_force_error` [%] (`normal`: mean, 1-sigma, optional
    bounds; `uniform`: bounds) and `thruster_misalignment` [deg]
    (`normal`, spread only) on a spacecraft. Each thruster of the
    spacecraft draws its own value once per run: one Basilisk dispersion
    per thruster. **Why:** the errors of a real thruster set are
    independent from thruster to thruster and fixed during a run.
  - The force error sets `MaxThrust` of the thruster's `THRSimConfig` to
    the nominal times `1 + e / 100`. **Why:** the force and the fuel
    tank's mass flow then change together and the specific impulse is
    kept. Basilisk's `thrusterMagDisp` scales the force only, so a
    stronger thruster would burn no more propellant.
  - The misalignment turns `thrDir_B` about the two axes across the
    nominal direction, each angle normal with mean 0. **Why:** the same
    model as the burn direction error (MC-42). Basilisk's
    `NormalThrusterUnitDirectionVectorDispersion` takes its turn axis
    from the positive octant only.
  - The draws come from `random`, in the Controller's order, so the
    batch seed reproduces them. The drawn values are in `run<N>.json`
    and are the labels `<name> thruster <thruster> force error [%]` and
    `<name> thruster <thruster> misalignment [deg]` (the angle to the
    nominal direction).
  - The flight software keeps the nominal values: its
    `THRArrayConfigMsg` was copied from the factory before the draw.
    **Why:** a real flight software does not know the error of its
    thrusters.
  - Refused, never drawn and ignored (`schema.scenario.thruster_error_refusal`,
    and again in the engine): a spacecraft whose run builds no thrusters
    (`thrusters_built`: thruster actuators and an `fsw_mode`, and
    `momentum_dumping` with reaction wheels); two errors of one kind; a
    force error on a thruster with `thrBlowDownCoeff`, whose thrust
    follows the tank pressure, not `MaxThrust`.
  - The service keeps the effector on the spacecraft's handle
    (`thruster_effector`); nothing else in a run changes.

## Monte Carlo phase C, item 4: reaction-wheel friction and bias, MC-C1c (2026-12-07)

The fourth dispersion of C1 (MC-36), the backlog item MC-C1c. The spike
is §6.4 of [`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md).
The work ran without questions. The scenario file stays at version 9
(MC-43). The golden files are byte-identical.

- **Decision MC-46: a Coulomb friction and a torque bias per wheel.**
  - `wheel_coulomb_friction` [N*m] and `wheel_torque_bias` [N*m]
    (`normal`: mean, 1-sigma, optional bounds; `uniform`: bounds) on a
    spacecraft. Each wheel draws its own value once per run, from
    `random` in the Controller's order (one Basilisk dispersion per
    wheel), so the batch seed reproduces them.
  - The friction is the drawn value itself: it replaces the wheel's
    configured `fCoulomb` in its `RWConfigPayload`
    (`ReactionWheelData[i]`, the factory's own object). It cannot be
    below 0: bounds and a mean below 0 are refused, and a normal draw
    without bounds is held at 0 or above. **Why:** the drawn value is the
    one the Runs table shows; a friction is a magnitude. The static and
    the viscous friction are not dispersed: no template has them.
  - The bias is a constant torque added to the wheel's commanded torque
    by `engine.wheel_torque_bias.WheelTorqueBias` (priority 21), between
    the command (`rwMotorTorque`, or the magnetic momentum management)
    and the wheel effector. **Why:** Basilisk 2.12.0 has no motor torque
    bias; the command message is the one place every control path of the
    wheels shares. The wheels still clip the biased torque to `u_max`.
    The module writes a new payload, so the flight software's own command
    (and every recorder of it) stays unbiased.
  - The service builds the bias module only for a batch with the bias
    (`SimulationService(wheel_torque_bias=(...))`), and so does a case
    run again. A plain run, and a batch without the bias, build the
    wheels as before.
  - Refused, never drawn and ignored (`schema.scenario.wheel_error_refusal`,
    and again in the engine): a spacecraft without reaction wheels that
    fly (`reaction_wheel` actuators and an `fsw_mode`); two errors of one
    kind.
  - Labels: `<name> wheel <wheel> Coulomb friction [N*m]` and `<name>
    wheel <wheel> torque bias [N*m]`, from `run<N>.json`.

## Monte Carlo phase C, item 5: propellant load and centre of mass, MC-C1d (2026-12-07)

The last dispersion of C1 (MC-36), the backlog item MC-C1d. The spike is
§6.5 of [`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md).
The work ran without questions. The scenario file stays at version 9
(MC-43). The golden files are byte-identical. Item C1 of phase C is
complete.

- **Decision MC-47: the fuel tank's starting load and an offset of the
  hub's centre of mass.**
  - `propellant_mass_kg` [kg] (`uniform`: bounds; `normal`: mean,
    1-sigma, optional bounds) is the drawn starting load itself, on the
    `propMassInit` of the spacecraft's `FuelTankModelUniformBurn`
    (Basilisk's `UniformDispersion`/`NormalDispersion`). Bounds and a
    mean outside 0 to the tank's capacity are refused; a normal draw
    without bounds is held there. **Why:** the same meaning as
    `dry_mass_kg` (the drawn value, not an offset); a load outside the
    tank has no meaning.
  - It needs a `fuel_tank` that the run builds (thrusters that fly). The
    station-keeping and constant-thrust propellant is not dispersed.
    **Why:** that propellant is a number in the app's own controllers,
    shared with the dry mass dispersion's bookkeeping (`hub.mHub`); a
    change there is a separate piece of work. The backlog item names the
    tank's mass.
  - `fsw.build_fuel_tank` takes an optional `models` list and adds the
    tank model to it; the service keeps it on the spacecraft's handle
    (`fuel_tank_models`). **Why:** `FuelTank` has no accessor for its
    model and a SWIG proxy takes no new attribute; the optional argument
    leaves every existing caller as it was.
  - `center_of_mass_b_m` [m] (`normal`: 1-sigma per axis, spread only;
    `uniform`: bounds per axis) is an offset added to the configured
    centre of mass on `hub.r_BcB_B`, with the classes of the body rate
    (`_AddedToNominal...`). It needs full attitude, as the inertia does.
    **Why:** an uncertainty around the configured value, as for the
    body rate.
  - The form starts a new propellant load at the spacecraft's own load
    with no spread (`dispersion_nominals`), and a centre of mass at no
    offset. **Why:** a start at 0 kg would empty the tank in every run.
  - Labels: `<name> propellant mass [kg]` and `<name> centre of mass x
    [m]` (y, z).

## Monte Carlo phase C, custom outcomes, MC-C2 (2026-12-07)

Item C2 of phase C, the backlog item MC-C2. The spike is §6.6 of
[`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md). The
work ran without questions. The scenario file stays at version 9
(MC-43). The golden files are byte-identical.

- **Decision MC-48: a custom outcome is a recorded series reduced to one
  number.**
  - `monte_carlo.outcomes` (optional, saved only when set): each entry
    has a `name` (a letter, then letters, digits and `_`; not a built-in
    outcome; unique), a `spacecraft`, a `series` (its name after
    `"<spacecraft>."`), a `reduction` and an optional `column`.
    Reductions: `minimum`, `maximum`, `mean` (the arithmetic mean of
    the samples), `final` (the last finite sample) of one column, and
    `maximum_magnitude` (the largest length of the row vector, all
    columns). **Why:** the owner's list in the plan (minimum, maximum,
    maximum of the magnitude, final, mean). The arithmetic mean is the
    mean of what the run recorded; the samples are at the record
    interval.
  - Non-finite samples are left out; a series with no finite sample
    gives no value. A series of several columns needs a `column` for
    the four one-column reductions. **Why:** a quaternion or MRP
    component, or one wheel, is a choice the user makes, not one the app
    guesses.
  - Each run computes its custom outcomes beside the built-in ones
    (`monte_carlo_results.custom_outcomes`), keyed
    `"<spacecraft>.<name>"`, with the unit of the series. A series the
    run did not record, or a column it does not have, gives no value; the
    run's log says why. **Why:** the schema cannot know a run's series;
    a run that succeeded must not fail for an outcome.
  - A requirement may limit a custom outcome of its own spacecraft, by
    name (`MonteCarloRequirementConfig.validate(custom)`); its unit is
    the batch's unit of that outcome. A run without the value is "not
    evaluated", as for a built-in outcome.
  - GUI: the requirement form keeps a custom outcome, shown as "(custom
    outcome)", and never replaces it by the first built-in outcome.
    Revised before release (2026-12-07): the Monte Carlo page has a
    **Custom outcomes** list (Add, Remove and the form under it, as the
    requirements'), and the requirement form offers each custom outcome
    of the scenario. **Why:** the page wrote its `MonteCarloConfig`
    without `outcomes`, so an edit on it dropped the outcomes written on
    the JSON page; the field tests ask for a widget for each field. The
    series is typed, not picked from a list: the series of a run are
    known only when the run is built. A new outcome is the largest body
    rate of the first spacecraft, a series that every run records.

## Monte Carlo phase C, convergence and more cases, MC-C3 (2026-12-07)

Item C3 of phase C, the backlog item MC-C3. The spike is §6.7 of
[`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md). The
work ran without questions. The scenario file does not change. The
golden files are byte-identical.

- **Decision MC-49: cases are added with their own index; the
  convergence is per requirement.**
  - `engine.monte_carlo.add_cases` runs cases N to N + M - 1 of a batch
    with a Controller whose `generateSims` adds N to each index. **Why:**
    Basilisk seeds a case from its index alone, so each added case
    draws what a batch of N + M cases draws for it, with or without a
    batch seed. A test compares two plus two cases with four.
  - The batch must be of the scenario as it is: the SHA-256 in its
    `archive.provenance.json` is the scenario's. N is the provenance's
    `monte_carlo_settings.num_runs`. **Why:** cases drawn from another
    scenario are not the same batch.
  - The cases run in `.adding-cases` inside the batch folder, then move
    in; the message files are joined with pandas. **Why:** the
    Controller empties its archive folder first. A hidden folder keeps
    an interrupted addition from making the batch folder "other".
  - The provenance is written again for N + M cases. `added_cases`
    lists each addition; `created_utc` stays the first batch's.
  - The command line has `monte-carlo SCENARIO --archive-dir DIR
    --add-cases M` (not with `--runs`, `--case` or `--overwrite`;
    `--processes` applies). The window has no command to add cases.
    **Why:** the slice names the engine and the statistics; a GUI
    command and a convergence plot are in "Later".
  - `monte_carlo_statistics.requirement_convergence` gives, for each
    case in case order, the N, k, estimate and bound of a requirement on
    the cases up to it, with the rules of `evaluate`. The command line
    prints the points at a quarter, a half, three quarters and all of
    the cases (`convergence_table`).
  - `runs_to_show(p, c, k)`: the fewest evaluated runs with the exact
    bound at or below p, with k runs not met. **Why:** this is the
    number a user needs to choose M. It assumes that no more runs fail,
    and the table says so in its title.

## Monte Carlo phase C, envelopes over time, MC-C4 (2026-12-07)

Item C4 of phase C, the backlog item MC-C4. The spike is §6.8 of
[`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md). The
work ran without questions. No file format changes. The golden files
are byte-identical.

- **Decision MC-50: an envelope is the runs' percentiles at each
  sample, for the thermal and operations batches.**
  - `monte_carlo_results.percentile_envelope(values, percentiles,
    method)`: `numpy.percentile` over the runs at each sample, one
    column per percentile in ascending order ("P5", ...). **Why:** the
    same function and model as the outcome statistics
    (`monte_carlo.percentile_method`), so a P95 means the same on every
    page.
  - The percentiles are the batch's own `percentiles` (P1, P5, P50, P95
    and P99 by default). **Why:** a second list would be a second
    setting for the same thing.
  - `to_result_set` adds `thermal_monte_carlo.<node>.envelope` and
    `operations_monte_carlo.<profile>.envelope`, computed when the
    batch is read. **Why:** the summary keeps every run's series
    already; no format step.
  - The view offers the envelope between the band and the runs. The
    band of MC-27 stays. **Why:** a user who reads the band keeps it;
    the envelope adds what the band cannot say.
  - The envelope describes these runs only, not a bound on another
    run. The model record of `monte_carlo.percentile_method` lists it.
  - An orbit batch has no envelope yet ("Later"). **Why:** the slice
    names the thermal and operations batches first.

## Monte Carlo phase C, other sampling: spike and engine, MC-C5a (2026-12-07)

Item C5 of phase C, first half: the backlog item MC-C5a. The spike is
§6.9 of [`developer/monte-carlo-plan.md`](developer/monte-carlo-plan.md).
The work ran without questions. No file format changes, except the
optional `sampling` key of `archive.provenance.json`. The golden files
are byte-identical.

- **Decision MC-51: a Latin hypercube gives the one-number dispersions
  their values; Basilisk still applies them.**
  - `engine.monte_carlo.latin_hypercube(N, d, seed)`: on each
    dimension, one run in each of N equal strata, at a uniform place in
    it. From the batch seed alone (0 without one), on its own stream.
    **Why:** every worker process must compute the same design without
    a file.
  - `_create_sim` notes the case index on the simulation; a wrapper
    (`_DesignedDispersion`) takes that case's value from the design.
    **Why:** the spike found that Basilisk passes the simulation to each
    dispersion after the creation function. `run<N>.json` and `--case`
    stay as they are; no `runInitialConditions`.
  - Designed: the uniform and normal dispersions of one number (dry
    mass, drag and SRP coefficients, density scale, propellant load).
    The vector and per-device dispersions keep Basilisk's draws.
    **Why:** each of those draws several numbers in its own way; a
    design for them is a later step.
  - A normal value is mean + sigma Phi^-1(u), clipped to its bounds as
    Basilisk clips its draw. The note of the draw is Basilisk's.
  - `run_monte_carlo(..., sampling=...)` takes `random` (the default)
    or `latin_hypercube`; the provenance's `monte_carlo_settings`
    records it. The scenario field and the form come with MC-C5b.
  - `add_cases` refuses a designed batch. **Why:** the strata are for N
    runs; an added case would not be in one.

## Monte Carlo phase C, other sampling: schema and app, MC-C5b (2026-12-07)

Item C5 of phase C, second half: the backlog item MC-C5b. Phase C is
done with it. The work ran without questions. The golden files are
byte-identical.

- **Decision MC-52: `monte_carlo.sampling` in the scenario, on the page
  and on the command line.**
  - `MonteCarloConfig.sampling`: `random` (the default) or
    `latin_hypercube` (`MONTE_CARLO_SAMPLING`). Saved only when not
    `random`. **Why:** schema 9 is not released yet (2.20.0 reads 8), so
    the field joins it without a step, as `monte_carlo.outcomes` did
    (MC-48). A file without the key opens as before, with the same hash.
  - `run_monte_carlo` takes the batch's sampling when no `sampling` is
    given; the provenance records it.
  - The Monte Carlo page has **Sampling** (Random, Latin hypercube) under
    the batch seed. `monte-carlo` prints the sampling when it is not
    random.
  - The statistics treat the runs as independent draws. **Why:** the
    bounds of a requirement for a stratified design need other methods;
    the model page says so.

## Trace every number, slices TR-R1b-01 to TR-R1b-06: the budgets and the thermal summary (2026-12-07)

Design `docs/developer/transparency-design.md` section 5.3, item 7. The
numbers start at TR-50: the open pull requests of R1a use TR-32 to
TR-42, and the branch of the deep trace (TR-R1b-14 to -17) takes the
numbers after them.

- **Decision TR-50: the mass budget's traces are in `MassBudget.traces`,
  with ids `mass/<spacecraft>/<key>`.** The keys are
  `line/<n>/growth_percent` and `line/<n>/growth_kg` for each line `n`
  of known mass, and `basic_dry`, `growth`, `propellant`,
  `system_margin`, `launch_mass` and, with a limit, `headroom`. A line
  of unknown mass has no trace: it has no figure. The sums name it in a
  note. A total names the traces it adds by their ids
  (`trace: mass/<spacecraft>/...`), so the Trace panel opens them. The
  percent's trace takes the table's value as its input: the policy's
  table is a constant of `config/materials.py`, not a parameter. The
  catalogue entries are `mass.*`. Their page is a new section of
  `docs/models/model-analyses.md`, where the mass budget is described;
  a new model page would also need a new chapter of the PDF edition.
  **Why:** the pattern of `engine.propellant_budget`; a key per figure
  that the page shows.
- **Decision TR-51: the power budget traces each known figure, with ids
  `power/<spacecraft>/<key>`.** The keys:
  `<mode>/item/<item>/effective|margined|margined_peak`,
  `<mode>/subsystem/<subsystem>/effective|margined|peak|margined_peak`,
  `<mode>/bus/<bus>/average|peak/<flow>`, `<mode>/average|peak/<flow>`
  and `duty_average/<flow>`; a flow is `load`, `unit_margined`,
  `system_margined`, `source` or `source_margined`. These are the
  numbers that the Power page computes; an item's average power, peak
  and duty cycle are inputs, not figures. An unknown figure has no trace:
  the findings already say which number is missing. The traces are
  made with the budget, on the GUI thread as before: the SBS example
  of five modes takes about 3 ms more and has 560 traces. The
  catalogue entries are `power_budget.*`, not `power.*`, which are the
  run's battery and degradation. Their page is a new subsection of the
  link, data and power page's "How each figure was computed". **Why:**
  every number of the page traced, at a cost far below the 50 ms of
  design rule 6.
- **Decision TR-52: the pointing budget's traces are in arcsec, with ids
  `pointing/<spacecraft>/<key>`.** The engine computes in radians; the
  traces take the rows' side of the boundary, so that a trace's value is
  the number on the page. The keys per requirement:
  `term/<contributor>/share` (one share per contributor, the same about
  each axis), `term/<contributor>/<axis>/mean|std`,
  `axis/<axis>/mean|std`, `axis/<axis>/group/<group>` (a correlated
  group's sum, a step of the root-sum-square) and
  `factor|mean|std|value|margin|status`. A TBD figure has no trace; the
  result's notes say why. The traces are made in `pointing_budget`
  from the requirements, the contributors and the results, so
  `evaluate` keeps its signature. The catalogue entries are
  `pointing.*`; their page is a subsection of
  `docs/models/model-analyses.md`, beside the mass budget's (there is
  no model page of the pointing budget; its rules are in the design
  note and the User Manual). **Why:** the page's numbers traced; the
  budget of the design note's example takes under 1 ms with its traces,
  so the GUI thread keeps PE-20.
- **Decision TR-53: the Budgets area's action takes the current cell; the
  data budget has no page.** On the Power, Mass and Pointing pages each
  table has "How was this computed?" without a hover icon, as the
  propellant budget's table. The current cell picks the figure: a
  flow's column its flow, a line's percent or kilograms, a
  requirement's mean, deviation, value, margin or status, a term's
  share, mean or deviation. A cell of an input (an average, a duty
  cycle, a limit, a probability) gives the row's main figure. The mass
  totals' labels have the action; the limit and the power budget's
  "Computed with" values are inputs, listed in the coverage test's
  `NOT_TRACED` with their reason, as is a note that starts with a count.
  The Equipment page shows inputs only, so the coverage test does not
  claim it. The app has no data budget page: the data totals are a
  run's, and the command line prints them. Their traces had no ids; now
  they are `data/<spacecraft>/<key>`. The "Data lost" source keeps its
  text, so `run --explain` prints the same. **Why:** the slice's goal
  read against the code; a new page of run results in a design area is
  a workflow choice for the owner.
- **Decision TR-54: the thermal traces are in `CaseResult.traces`, with
  ids `thermal/<spacecraft>/<case>/<key>`.** The keys:
  `node/<node>/min_c|max_c|mean_c|cold_margin_k|hot_margin_k|status`,
  `flow/<node>/<kind>`, `heater/<heater>/duty|energy_wh|
  orbit_average_w|sized_w` and `radiator/<node>/emitted_w|absorbed_w|
  rejected_w`: every number of the summary, heat-flow, heater and
  radiator tables. `summarise` builds them from the solution it reads.
  An extreme names its sample and time; a temperature sample's source
  is `computed:`, because the solve's series are not in the run's
  results, so there is no series that the app could open. An orbit
  average's inputs are the integral over the last full orbit and its
  length, the two numbers that `_average` divides. The rule of a node's
  status moves to `thermal.results.limit_status`, so that the engine
  owns the verdict that its trace names; `gui.thermal_widget.node_status`
  calls it. The sized power names the solver's search (T-12) and is not
  computed again from its trace. The catalogue entries are `thermal.*`,
  explained in a new subsection of `docs/models/thermal.md`. The
  equations are this project's own; no other tool's code or rules.
  **Why:** the slice's three kinds of value, and the other numbers of
  the same tables, which the next slice gives the action.
- **Decision TR-55: the Thermal page's action is on its four tables; the
  Notes tab's checks and the plots have none.** The Summary, Heat
  flows, Heaters and Radiators tables have "How was this computed?"
  without a hover icon; the current cell picks the value of the case
  (the Summary's row names its case, the other tables show the case
  picked). An input's column (an operating range, a heater's power, a
  radiator's area, the node's name) gives the row's main figure: the
  status, the orbit-average power, the rejected heat, the solar flow.
  The window connects the page's `calculation_requested` to the
  Calculation panel, as the other pages. The coverage test claims the
  page with the four tables (it needs a run and a solve:
  `requires_basilisk`). Not traced: the Notes tab's solver checks (the
  start, the orbits, the energy residual and throughput, the half-step
  change), which check the solution and are not results; the beta
  angle's range, an input of the cases' loads; the plots, whose series
  are the solve's own and have no lineage yet; the count of findings.
  **Why:** the numbers that the page computes have their trace; the
  others are named here with their reason.

## Run › Thermal on Windows CI: the look, a hidden page and a plot's height (2.22.0, 2026-12-08)

PR #384 (job 147116614588) and #378's head `e72e6c2` (job
146923236714; its next run passed) failed on Windows, twice with the same
numbers and both times on worker `gw0`:
`test_the_sweep_table_fits_the_page_at_1280[inspector]` (the sweep table
scrolled sideways for 3 s) and
`test_the_screen_plot_is_made_at_the_view_s_size_in_the_theme_by_a_worker`
(`(978, 240) == (978, 229)`: the heat-flow plot's picture 11 px higher
than its view). R1a's Inspector is not the cause: with the theme, the
Inspector's least width (88 px, the dock 135 px), the dock's width and the
page's width are the same on `develop` and on the integration branch.

- **Why the failures came and went: the look.** Neither test applies the
  app's theme. They measure the look that earlier tests in their xdist
  worker left: Qt's own when none applied the theme, the app's when one
  did (many apply it and restore it only in part). Which tests a worker
  runs first depends on the distribution, so adding tests (#374, #378,
  #379) changed it. The 978 px width of the failing plot is the width it
  has in the app's look (974 px in Qt's own). On Linux, in the app's
  look, the plot test fails each time (`(978, 240) == (978, 239)`), on
  `develop` too.
- **Decision: a plot view gets a picture of its own height down to its
  least height in a layout** (`svg_plot.MIN_RENDER_SIZE` 480 x 160 px,
  was 480 x 240 px). **Why:** a view is never lower than
  `MIN_HEIGHT_PX` (160 px), but a view lower than 240 px got a 240 px
  picture drawn smaller: in the app's look the heat-flow plot is 229 px
  high on Windows at 1000 x 640 (239 px on Linux), because UI-21 gives
  the table its rows first, so its text was drawn at 95 % of the theme's
  sizes. A heat-flow plot made at 978 x 160 px keeps its title, axis
  titles, ticks and legend readable at the theme's sizes. T-40's
  "drawn smaller" now applies only below what a layout gives. UI-21
  (the table first, the plot down to 160 px) stays: giving the plot
  240 px would take rows from the table at 1280 x 560.
- **Decision: a part shown or hidden on a hidden page lays the window
  out at once** (`widgets.least_size_changed`, called by the Timeline
  when its model-analyses, thermal-limits or planned-activities filter
  shows or hides). **Why:** Qt does not count a widget shown on a hidden
  page in the page's least size (the layouts keep their old sizes,
  nested layouts too) and ignores `updateGeometry()` from it. The
  Timeline page with the "Thermal limits" filter needs 1039 px instead
  of 923 px (Linux, app's look), which leaves the Inspector 161 px
  instead of 277 to 320 px and gives the sweep table the 1005 px its
  947 px of headings need. The window took that width only when another
  change laid it out; 2.14.2's `AreaPage.event` passes on only a
  request Qt sends, and Qt sends none in this case. Measured with a
  window of an area stack and a 420 px dock: without the call the stack
  stayed 854 px wide with the filter shown (its least width still read
  812 px) after 300 ms; with it the least width is 922 px at once and
  the stack 922 px after one event. The helper drops the kept sizes of
  the layouts from the widget up to its first shown parent and calls
  `updateGeometry()` on each; it does not lay out the hidden page and
  does not ask it a height for a width (K-40).
- **Decision: the two tests stay as they are; new tests run them in the
  app's look** (`app_look` fixture in `tests/gui/conftest.py`, which
  restores the style too). **Why:** no test is weakened; the new tests
  fail without the fixes, whatever ran before them in the worker.
- **Not changed:** `test_shell_chrome.py::test_a_reported_path_is_not_clipped_in_the_status_bar`
  also depends on the look earlier tests leave: after
  `test_thermal_views.py::test_a_theme_switch_redraws_the_plot_in_the_new_theme`
  (whose `restored_theme` fixture leaves the app's style) it fails on
  `develop`'s code too (511 px for 509 px). It has not failed in CI; it
  is noted here, not fixed.

## The sweep's headings in three lines (2.22.0, 2026-12-08)

On `ac9b9ca` the Windows runner (#384, job 147203400365) passed the two
tests above and failed only the new one that runs the sweep test in the
app's look: the sweep table still scrolled sideways beside the
Inspector at 1280 x 720. On Linux, in the app's look, its headings need
947 px at least (1028 px whole) and the view has 1005 px (the Inspector
161 px, the page 1039 px). The heading "min [°C]" or "max [°C]" (51 to
54 px of text) was the widest line of nearly every column. Text on
Windows is wider: 2.13.1 measured that Budgets › Power needed more than
879 px there for 821 px on Linux (7 % or more). The job printed no
widths.

- **Decision: a sweep's heading is the node's name over its extreme
  over its unit** ("radiator" over "min" over "[°C]"). **Why:** a
  column is now as wide as the node's name: on Linux the headings need
  859 px at least (was 947) and 931 px whole (was 1028), so the whole
  table fits the 1005 px with 74 px to spare, and its least width fits
  with 146 px, more than Windows' wider text takes (9 % of 947 px is
  85 px). The values (34 to 42 px) are narrower than every heading. The
  table keeps a column per node and extreme, as 2.13.1 chose. A
  narrower Inspector was not chosen: at 1280 px it has its least width
  already (161 px for 135 px least).
- **Decision: the sweep test names the widths it measured when it
  fails** (`_sweep_widths`). **Why:** the Windows job gave no number to
  reason from; the check itself is the same (`docs/ui/TEST_CHANGES.md`).

## Trace every number, slices TR-R1b-11 to TR-R1b-13 and TR-R1b-17: Monte Carlo, Explain and the documents (2026-12-08)

Design `docs/developer/transparency-design.md` section 5.3, item 8. The
numbers start at TR-70: TR-53 to TR-55 are on the branch of the budget
pages (#381), the session of TR-R1b-07 to TR-R1b-10 takes the numbers
after them, and TR-60 to TR-62 are the deep trace's.

- **Decision TR-70: a Monte Carlo statistic's trace has one input per
  run, with a `run_input` ref `Ref("run_input", "run<N>.json",
  index=N)`.** `monte_carlo_statistics.statistic_trace(batch, label,
  statistic)` explains N, the minimum, the maximum or a percentile of
  an outcome column; `monte_carlo_results.spread_trace(batch, item,
  key)` explains a 1-sigma tile. The ids are
  `monte_carlo/<label>/<n|minimum|maximum|p<P>>` and
  `monte_carlo/<item>/spread/<key>`. The runs left out are notes, by
  number: a successful run without the outcome, and each failed run. A
  percentile has p and N as intermediates and names
  `monte_carlo.percentile_method` as its model; a spread names
  `monte_carlo.spread_statistic` and has N, ddof and the mean. A
  spread's input of an orbit batch is the run's final offset from the
  batch mean in metres (the tile shows km); a thermal spread is in
  kelvin, its inputs in degC. The value comes from the same NumPy call
  as the Statistics tab and the tiles. Four catalogue entries
  `monte_carlo.*`, explained in a new section of
  `docs/models/monte-carlo-statistics.md`. **Why:** the design's record
  names the run; the ref's index is the case number, so the app opens
  `run<N>.json` and Run This Case without parsing the name. A trace is
  made when asked, not stored: a batch can hold 100 000 runs.
- **Decision TR-71: the Monte Carlo page's action is on the Statistics
  table's current cell and on the 1-sigma and extreme tiles; Go to on a
  `run_input` picks the run's row of the Runs tab.** The column gives
  the statistic (N, the minimum, a percentile, the maximum); the
  outcome's name and unit give N. The tiles "Runs", "Failed",
  "Altitude, end" and "Requirements met" get no action: they are counts
  of the batch or a range, not a statistic of an outcome. The Runs
  row is what the run drew, and Run This Case acts on the picked row,
  so the existing command needs nothing new; the status bar names
  `run<N>.json`, which holds the seeds too. The Trace panel lists at
  most 100 inputs (`MAX_INPUT_ROWS`) and says how many more; Copy,
  Copy JSON and Export... hold them all. **Why:** a statistic of a
  batch of 100 000 runs has 100 000 inputs; the panel drew 100 of them
  in 76 ms. **Measured, not met:** one trace takes 15 ms at 1 000 runs,
  36 ms at 10 000 runs and 0.36 s at 100 000 runs on the GUI thread,
  above the design's 50 ms. A worker would need an asynchronous
  provider in `gui.trace_affordance`; it is left for a later slice.
- **Decision TR-72: Explain's tiles have traces by their label, made in
  the explanation's worker.** `scenario_explainer.tile_traces(scenario)`
  gives Spacecraft, Duration, Gravity, Mode and, for one spacecraft,
  Orbit, Inclination and Altitude (or From the centre); ids
  `explain/<label>`. A tile that shows a setting (Gravity, Mode,
  Inclination, From the centre) is a trace of kind `input` with its
  fields; the others are analysis figures. Orbit's trace has the value
  "SSO" or "Classical" and the rule's inputs, so the label is
  explained, not only the numbers. The fields of the orbit are named
  from the spacecraft (`orbit.inclination_deg`), and the explanation's
  title names the spacecraft, so Go to opens its form. The table of
  several spacecraft gets no traces: its orbit column is a short text
  of the same rule, and its rows can group spacecraft. **Why:** the
  worker already reads the scenario off the GUI thread; a trace per
  tile label needs no new place in `ScenarioExplanation`, whose shape
  other code reads.
- **Decision TR-73: the third template of the deep trace is 07, at its
  control torque.** Template 07 (ADCS hardware) was used only for the
  seeds (its gyro). Its control torque, from `mrpFeedback`, has the
  inputs that tell how the loop works: the guidance error and the
  wheels' speeds. The wheels' speeds in turn come from the motor torque
  command. Both agree to 0.0 at t = 300 s. The how-to page
  `docs/user-manual/trace-a-number.md` gets three sections (the inputs
  of a sample, a Monte Carlo statistic, a tile of the overview) and the
  User Manual's "Trace a number" one paragraph. **Why:** the attitude
  loop is the template's subject; a torque that agrees shows that the
  run again rebuilds the flight software too, not only the dynamics.
  R1b is done on this branch's side; TR-R1b-04 to -10 are on other
  branches.

## Trace every number, slices TR-R1b-07 to TR-R1b-10: the design checks, the model analyses, the re-entry and the plan (2026-12-08)

Design `docs/developer/transparency-design.md` section 5.3, item 7. The
numbers TR-80 to TR-89 are kept for these slices: the budgets' branch
uses TR-50 to TR-55, the deep trace TR-60 to TR-69, and the other open
slices of R1b take the numbers between.

- **Decision TR-80: the design checks' traces are in
  `DesignReport.traces`, with ids `design/<spacecraft>/<key>`.** The
  keys: `fov/<item>/<configuration>/blocked|standard_error|part/<part>`,
  `plume/<thruster>/...` the same, `thrusters/com_bol|com_eol|rank_bol|rank_eol`,
  `thruster/<name>/torque_bol|torque_eol|arm_change`,
  `launcher/part/<part>/outside`, `launcher/parts_outside|faceting_error|mass|com_height|com_lateral`.
  The mass budget's traces are in the same dict under `mass/<key>` and
  keep their ids. A blocked share is a count of rays (`n_b / n`), as
  the ray caster computes it. A vector is a text value with six
  significant figures and its components as intermediates; the units
  are those of the page (percent, millimetres). The catalogue entries
  are `design.*`; their page is a new section of
  `docs/models/model-analyses.md`. **Why:** the pattern of the mass
  budget; every number of the page with its own trace, and no second
  computation.
- **Decision TR-81: the analysis pages of these slices share
  `gui/analysis_traces.py`.** A table's current cell (its model row and
  column) names the keys of its figure; the first key with a trace
  opens first, and every other trace of the analysis follows it, so a
  `trace:` source opens in the Trace panel. A value sheet's rows name
  their key. The pages' coverage test is
  `tests/gui/test_analysis_traces.py`, not the table of claims in
  `tests/gui/test_trace_affordance.py`. **Why:** one way for four
  pages; the budgets' branch edits that table at the same time.
- **Decision TR-82: the model analyses' traces are in
  `RunReport.traces`, with ids `analyses/<spacecraft>/<key>`.** The
  keys: `disturbance/<source>/max|mean|orbit_average|analytic_worst`,
  `momentum/needed|wheels/<axis>`, `momentum/max`,
  `blinding/<item>/percent|minutes`,
  `obstruction/<station>/pass_minutes|obstructed_minutes`,
  `shading/<cells>/mean|max`, `exposure/<face>/ao_fluence|sun_hours|erosion`
  and `brightness/<site>/visible_minutes|brightest`. A figure that one
  sample decides (a largest, a smallest) names that sample with a
  `series` ref and its index; a sum or an integral over the run is an
  input with the series' ref and no index, and the test computes it
  again from the series. The catalogue entries are `analyses.*`; their
  page is a new section of `docs/models/model-analyses.md`. The traces
  are made with the report, on the GUI thread as the report was:
  measured on a synthetic run of 2001 samples with every table, the
  report takes 2.6 ms, of which its 36 traces take 1.2 ms.
  **Why:** every number of the page traced from the arrays it was read
  from, with no copy of the series in the trace.
- **Decision TR-83: the re-entry estimate's traces are in
  `ReentryEstimate.traces`, with ids `reentry/<spacecraft>/<key>`.** The
  keys: `fragment/<part>/demise_altitude|surviving_mass|impact_energy|casualty_area`
  for the reported bound (`eps = 1`), `demise_prone/<part>/...` for the
  other, and `casualty_area`, `casualty_area_demise_prone`, `risk` and
  `verdict`. The descent is a numerical integration; its trace does not
  repeat it. It gives the heat stored when the descent ended and the
  thresholds, which is the step that decides the figure. A test of the
  integration itself is in the same file, against the terminal speed.
  The catalogue entries are `reentry.*`; their page is a new section of
  `docs/models/reentry.md`. **Why:** the trace shows the decision a user
  can check by hand; the integration has its own tests.
- **Decision TR-84: the plan's resource traces come from the plan
  itself (`operations/traces.py`), with ids `plan/<spacecraft>/<key>`.**
  The keys: `activities`, `contacts`, `contact_time`, `min_soc`,
  `max_memory`, `lost`, `downlinked`, and at a time `soc_at`,
  `memory_at` and `next_in`. A plan read from its file has the same
  traces, and the plan file does not change. The lowest state of charge
  and the data figures are the planner's results on its grid: their
  traces name the model and the capacities, not each step. **Why:** one
  source for a plan made now and a plan opened later; the file format
  stays as it is.
- **Decision TR-85: Run › Plan shows "Resources over the horizon".** A
  table per spacecraft with the plan report's summary columns. **Why:**
  the backlog asks for the plan's resource figures with the action, and
  the page showed none over the horizon; the report already defines the
  columns. The compare and robustness tables keep no action: their
  figures are the summary's figures of two plans, or statistics over
  draws, which a later slice can trace.

## The calculation report's worker is no child of the Exports page (2026-12-08)

CI's test processes crashed now and then while running
`test_exports_page.py::test_the_calculation_report_is_written_from_the_exports_page`
(Linux `test`, #388 at `28b55fc`, job 147292878612; #381 at `0693253`,
job 147387217537). Faulthandler showed the `_ReportWorker` thread still
in its `run()` and the GUI thread aborting while the test function's
locals were freed; the core's native stack was `QWidget::~QWidget` ›
`QObjectPrivate::deleteChildren` › `QMessageLogger::fatal` › `abort`.
The worker was a Qt child of the page. It emits its result from its
last line; the test returns when that result arrives, pytest-qt keeps
only a weak reference to the page, and the page and its still running
child were destroyed: "QThread: Destroyed while thread '' is still
running" (SRelD K-44). A test that holds the thread 0.5 s after its last
emit reproduces it every time; so does deleting the page while the
report is written, as a window that closes does.

- **Decision: the report worker has no parent; the module keeps it in
  `_REPORTS` until its `finished`, and the page's result slot waits for
  the thread to return before it lets go of it.** **Why:** the pattern
  the Trace panel's and Compare's export workers already use; a page
  deleted at any moment no longer destroys a running thread, and the
  wait is microseconds (the thread is on its last line).
- **Decision: closing the window waits for a report being written**
  (`ExportsPage.wait_for_report`, as for the other exports). **Why:** a
  report is not cut off, and no report thread runs when the application
  ends.
- **Decision: the existing test is unchanged; two new tests delete the
  page right after the report and while it is written,** with the
  worker slowed by `monkeypatch`. Both crash the test process without
  the fix. **Why:** they make the race certain instead of rare.
- **Not this cause: the Windows crashes** in
  `test_theme.py::test_every_command_button_has_an_icon` (#381 at
  `0693253`, job 147387243792) and
  `test_workspace.py::test_the_layout_is_kept_and_reset` (#373 at
  `66c86ca`, job 146596270151; #381 at `ea4d147`, job 147013991482).
  The report worker did not exist at the last two commits, and those
  tests do not write a report. The Windows jobs print no faulthandler
  output and keep no crash dump, so their cause is not known; they stay
  under K-44.

## The status bar's room for a message, and when its entries show (2026-12-08)

`test_shell_chrome.py::test_a_reported_path_is_not_clipped_in_the_status_bar`
failed or passed by the order of the tests in a process. "Run › Thermal
on Windows CI" above put this on the look. That is not the cause: in
both orders the test measured with the same style (the app's), font
(Inter 13 px, the bar 12 px) and sheet. What changed was the entries in
the status bar. The window shows an entry that needs attention
("Reference data: 10 of 18 need attention", "Earth orientation: none
(IAU_EARTH)" on a machine without the kernels) only when its first read
of the reference data is shown. For the first window of a process a
worker reads the files, which takes longer than the test; a later window
shows that read at once (`DataPanelWidget.refresh_in_background`). So
the test saw the entries only after an earlier test had opened a
window, for example
`test_dark_theme.py::test_a_live_switch_restyles_every_open_view`.
With the entries shown, the message ran 2 px under the first entry
(`511 < 509`): `feedback.show_status` counted each thin rule between two
entries at its size hint, 3 px, but the rule has a fixed width of 9 px.

- **Decision: `show_status` counts each entry at its size hint or its
  least width, whichever is larger.** **Why:** a fixed-width entry (the
  rules) takes its least width in the layout; with every entry shown
  (View › Status Bar: All Details) the message ran 20 px under the
  first entry (`168 < 148`). An entry that the layout gives less than
  its size hint (an elided label) only leaves more room.
- **Decision: the two status-bar tests wait for the window's first read
  of the reference data** (`_wait_for_the_status_entries`), and a new
  test shows every entry. **Why:** the test then measures the same bar
  whatever ran before it in the process. The `app_look` fixture does not
  help here: the module's window already applies the app's theme, and
  the look was the same in both orders.
- **Decision: once the bar is laid out, the message also stops 8 px
  before the first entry's left edge.** `QStatusBar` draws a message
  from x = 6 to 2 px left of its first permanent entry, and the layout
  can give the entries more than they ask for. On Windows CI (#393) the
  new test measured 183 px of text and 183 px to the first entry. The
  tests now check the text against that edge less 8 px; the old code
  failed this locally too (`502 <= 509 - 8`). **Why:** the edge of the
  laid-out entries is what Qt clips at; the sum of the size hints stays
  as the limit before the first layout.

## Evidence of a crashed test worker on Windows CI (SRelD K-44, 2026-12-08)

On the Windows CI job (`platforms`), pytest-xdist workers crash in native
code now and then, each time in another GUI test (`test_workspace`,
`test_theme`, `test_wheel_in_dialogs`). The job shows only "worker 'gwN'
crashed while running ...": no faulthandler output (a worker's standard
error does not reach the log) and no dump. The Linux job keeps core dumps
and prints their native stacks; the Windows job had nothing like it.

- **Decision K44-1: each pytest process writes the order of its tests
  and faulthandler's output to files of its own, when
  `SMS_CRASH_EVIDENCE_DIR` names a folder** (`tests/crash_evidence.py`,
  registered by `tests/conftest.py`). The files are
  `<worker>-<pid>.order.log` (a line when each test starts and when it
  ends) and `<worker>-<pid>.faulthandler.log`. Faulthandler is pointed
  at the file when the session starts, after pytest's own plugin set it
  to standard error, and again after pytest turns it off at the end, so
  a crash while the interpreter exits is kept too. **Why:** a plugin in
  the suite needs no change to the test command and works the same with
  and without xdist. The process id in the name matches a Windows dump
  (`python.exe.<pid>.dmp`). The last `start` line without its `end`
  names the test that was running. Without the variable nothing is
  registered, so local runs and the Linux job do not change.
- **Decision K44-2: the Windows job keeps a full dump of a crashed
  `python.exe` (Windows Error Reporting LocalDumps, DumpType 2, at most
  5) in the same folder, and uploads the folder for 7 days.** A
  deliberate crash before the tests checks that a dump is written, then
  deletes it, as the Linux job checks its core dumps. The step cannot
  fail the job (`continue-on-error`), and the upload runs also when the
  tests fail or the job is cancelled. **Why:** a full dump has every
  thread's native stack and the Qt objects; a minidump may not hold
  what the crash needs. A full dump of a worker is large, hence the cap
  and the short retention. The test command, its options and its
  results are unchanged.
- **Decision K44-3: the step turns Windows Error Reporting on, and
  logs the state of its service.** On #392's first run, the self-check
  wrote "no dump written": the hosted Windows runner kept no dump of
  the deliberate crash. The per-process files of K44-1 were written. The
  step then set `Disabled` to 0 and started `WerSvc`. On the next run
  the service ran, and still no dump was written. The likely cause is
  the self-check: `faulthandler._read_null()` sets
  `SEM_NOGPFAULTERRORBOX` before it crashes, so that Windows Error
  Reporting does not see the crash. A test worker does not do this. The
  self-check now crashes with `RaiseFailFastException`, which goes to
  Windows Error Reporting directly. The service settings stay. On the
  CI run of that change (b9e2cdc), the fail-fast crash also wrote no
  dump, with `WerSvc` running. So the cause is not in the self-check:
  LocalDumps does not work on the hosted runner as configured. One
  possible cause, not tested: the runner's job object stops a process
  that crashes before Windows Error Reporting runs. The step stays. A
  native stack needs another method, for example a `MiniDumpWriteDump`
  call in the process. This is open. **Why:**
  a dump has the native stack that the per-process files lack. The step
  stays evidence only (`continue-on-error`), so a failure changes no
  result.

## See the pipeline, slice TR-R2-01: the pipeline model (2026-12-09)

Design `docs/developer/transparency-design.md` section R2.

- **Decision TR-86: the class of a module comes from the task list that
  `AddModelToTask` keeps, not from the graph.** Basilisk's
  `GetMessageConnectionGraph` gives no class. `engine/pipeline.py`
  matches each graph module to the Python object in `sim.TaskList` by
  task, tag and execution order (higher priority first, then the order
  of addition, as Basilisk runs them), and keeps the class's name and
  module. The snapshot also keeps the rate (0 for a period of 0), the
  process and task priorities, the input messages, the payload type of
  each message and connection, and the linked inputs whose source is no
  module (`unresolved`; in the templates, configuration messages that
  Python writes once). The keys of decision TR-16 do not change, so the
  lineage and the deep trace read the same values. **Why:** the
  framework is not changed (hard rule), the match uses only public
  attributes, and every module of templates 01, 14 and 26 gets its
  class.

## See the pipeline, slices TR-R2-02, TR-R2-03 and TR-R2-10: owners, the build journal and the reader (2026-12-09)

Design `docs/developer/transparency-design.md` section R2.

- **Decision TR-87: a module's spacecraft and device come from its
  tag.** `pipeline.owner_of` reads the tag's form: the spacecraft's name
  alone is its hub; `<name>_<device>` and `<name><Device>` (an
  upper-case letter after the name) are its devices, and the longest
  name that fits wins; `geodeticProxy_<name>` is a prefixed device. A
  table (`SHARED_TAGS`) lists the shared modules: SPICE, eclipse,
  atmosphere, space weather, magnetic field, wind, planet orientation
  and ground stations. Flight software is each `Basilisk.fswAlgorithms`
  module and seven of SpaceMissionStudio's controller classes
  (`SMS_FLIGHT_SOFTWARE`); the data ledger and the downlink gate model
  the on-board storage, so they are not flight software. The snapshot
  itself does not change: `with_owners` adds the owner on request.
  **Why:** the build already names each module after its spacecraft,
  so no table per module is needed; all 847 modules of the 46 templates
  that build (31 needs a download) get an owner or are shared.
- **Decision TR-88: the build journal is a recorder that is active per
  thread and off by default.** `engine/build_journal.py` keeps one entry
  for each attribute that the build sets: the module's tag and class,
  the attribute path, a plain copy of the value, the source kind (field,
  parameter, engine default or Basilisk default), the field path or
  parameter name, and the unit. `SimulationService(journal=True)` holds
  a `BuildJournal` in `service.journal`; `build()` and `initialize()`
  make it active (a `ContextVar`), so build code calls
  `build_journal.record(...)` with no new argument. Without the flag the
  journal is `OFF`: `record` does nothing and checks nothing (66 ns a
  call, against 640 ns when on). A second record of an attribute is a
  second entry; `last()` gives the value as built. Segment services of a
  long run and Monte Carlo dispersions set after `build(initialize=False)`
  are not in the journal yet. **Why:** slices TR-R2-04 to TR-R2-08 add
  record calls in many builders, and a context journal needs no change
  to their signatures; a normal run must not pay for it (TR-4), and a
  build in a worker thread must not write to another build's journal.
- **Decision TR-89: the reader gives plain entries and never changes
  the simulation.** `pipeline.read_attributes` and
  `pipeline.read_payload` give a list of entries (`name`, `value`,
  `type`, `note`, `fields`). Values are bool, int, float, str, None or
  nested lists; an n x 1 Eigen column is a flat list; nested objects are
  read to 2 levels and lists to 256 items, with a note when cut; an
  uncommon type is its `repr` with a note; an attribute that fails gets
  a note and the read goes on. Messages, callables, SWIG pointers and
  the Basilisk logger are left out. An unlinked C++ output is not read,
  because `Message.read` sets `isLinked` and some modules then write it;
  an unlinked input is not read, because Basilisk stops on it; a C
  message is read through its payload pointer. **Why:** the inspector
  and the debug reader must show the build as it is, the framework is
  not changed (hard rule), and TR-R2-11 can add units to plain entries.

## See the pipeline, slices TR-R2-04 and TR-R2-11: the journal of the dynamics, and the reader's headers (2026-12-09)

Design `docs/developer/transparency-design.md` section R2.

- **Decision TR-90: the journal names a gravity body `gravBody.<name>`
  and lists each field of a computed value.** A gravity body has no
  ModelTag; its tag is `gravBody.<name>`, the name as the scenario and
  Basilisk's `gravBodyFactory` spell it (`gravity_field.body_tag`). Its
  field model is on the same tag as `gravityModel.*`. The integrator
  step is on the task `dynTask`. A value made from several fields is
  `FIELD`; its detail lists each path, separated by ", ", then an
  optional note in parentheses. A planet's mu and radius are
  `BASILISK_DEFAULT`, a small body's `ENGINE_DEFAULT`. The coefficients
  are not copied: the entry gives the file and the scaling. The hub
  mass that controllers change during the run, SPICE (TR-R2-05) and
  the Monte Carlo dispersions are not in this slice. **Why:** the
  bodies are shared by all spacecraft, so one tag per body is shorter
  than one per spacecraft; paths that `schema.fields.field_at` reads let
  the field-usage map (TR-R2-19) link each field to the attribute it
  sets.
- **Decision TR-91: the reader finds the C header by the class of the
  object.** A payload class `XMsgPayload` has the struct `XMsgPayload`
  (`architecture/msgPayloadDefC/XMsgPayload.h`); a module class `X` of
  `Basilisk.fswAlgorithms.X` in the export catalog has its
  configuration struct. `cdecl.vendored_struct` reads, checks and
  parses each header once per process. With a header, the fields come
  in its order, a field the object lacks gets a note, and the other
  attributes follow; `c_type` is the declaration as written and `unit`
  the text in the brackets. Without a header the three keys are "".
  `SCStatesMsgPayload` is not in the vendored set, so the hub's state
  has no units yet. Found on the way: Basilisk's
  `GetMessageConnectionGraph` is not stable for template 06: the first
  call lists the eclipse input `positionInMsgs[0]`, each later call
  leaves it out. The test takes one snapshot first and says why.
  **Why:** one rule for top-level and nested objects, no second copy of
  the headers, and the export's checked sources stay the only source of
  the C declarations.

## CI: one run per commit of a branch (CI audit F1, 2026-12-09)

- **Decision CI-1: the SpaceMissionStudio workflows run on push only
  for `develop`.** `spacemissionstudio.yml` and
  `spacemissionstudio-licences.yml` keep their path filters, their
  `pull_request`, `workflow_dispatch` and `workflow_call` triggers, and
  get `push: branches: [develop]`. A branch with a pull request is
  checked by the `pull_request` run; a branch without one gets no run;
  a tag push starts none. The Basilisk workflows (`pull-request.yml`,
  `canary.yml`, `merge.yml`, `nightly-wheels.yml` and the others from
  upstream) do not change (the owner, 2026-12-09). **Why:** in the 90
  days to 2026-12-08, 630 of the 886 push runs on other branches ran
  again as a `pull_request` run on the same commit, about 84 runner
  minutes each since 2026-12-01, so about 4,100 runner minutes a week.
  The two runs did not cancel each other, because their concurrency
  groups differ (`refs/heads/<branch>`, `refs/pull/<n>/merge`). The
  release check needs a successful run on the head of `develop`
  (`spacemissionstudio-release-check.yml`), and push runs on `develop`
  stay.
- **Decision CI-2: Basilisk's "Pull Request" workflow is turned off in
  the repository settings, and SpaceMissionStudio runs the pre-commit
  hooks itself.** The owner turned off "Pull Request"
  (`pull-request.yml`) in the repository settings on 2026-12-09, to free
  the runners for the R2 pull requests. Its file does not change, so a
  sync with upstream stays clean; "Enable workflow" turns it on again.
  The owner keeps "Nightly Wheels" (`nightly-wheels.yml`) on
  (2026-12-09). Before that, the
  SpaceMissionStudio workflow gets a `pre-commit` job: the hooks of
  `.pre-commit-config.yaml` on the files a pull request or a push to
  `develop` changes, as Basilisk's `pre-commit` job ran them. It
  replaces the two hooks of the `docs` job. "Canary Build" and "Merge
  to develop" stay on. **Why:** the owner asked not to change the CI
  files that come from Basilisk (2026-12-09). SpaceMissionStudio
  installs `bsk==2.12.0` from PyPI and does not use the framework that
  "Pull Request" builds: 641 of its 656 runs in 90 days were for
  SpaceMissionStudio-only pull requests, about 3,900 runner minutes a
  week, and its Windows job failed on each one (K-45). A pull request that
  changes the Basilisk framework gets no framework build until "Pull
  Request" is turned on again.
- **Decision CI-3: the long test jobs run in shards.** The test suite
  gets the option `--shard K/N` (`tests/conftest.py`, `tests/shards.py`):
  a test runs in shard `crc32(node ID) mod N + 1`, so the N shards run
  each test once, with no list to keep up to date. The Linux `test` job
  runs in 2 shards and the Windows `platforms` job in 3. A new `quality`
  job combines the Linux shards' coverage data (`coverage combine`) and
  test reports, and then runs the metrics with the same limits (90 %
  statements, 80 % branches) and the checks that need no test run (lint,
  AppStream, DRDs, pip-audit, traceability). The offline tests, the
  network audit and the Windows 3D View tests run in shard 1 only.
  **Why:** a pull request waited about 90 minutes for the Windows job
  (85 to 90 minutes in December 2026), and each fix or re-run waited as
  long again. A shard takes about a third of the tests; the runner
  minutes grow only by the set-up of each shard. With 7,287 tests the
  three shards hold 2,400, 2,422 and 2,465. The first sharded run found
  a dependence between two GUI tests: a Ctrl+C click left Ctrl held for
  the next test in the process. A fixture now releases a held modifier
  after each GUI test (`docs/ui/TEST_CHANGES.md`).
- **Decision CI-4: no release until release R2 is complete.** The R2
  slices merge to `develop` without a release each; one release follows
  when the last R2 slice is in `## Done` (the owner, 2026-12-09). A fix
  that users of a published release need before then goes to the owner
  first. **Why:** each release took 4 to 5 hours of release pull
  request, CI, frozen `develop`, tag and build, and the publication
  records.

## See the pipeline, slices TR-R2-05 to TR-R2-09: the journal of the environment, power, flight software, sensors and actuators, and its coverage (2026-12-09)

Design `docs/developer/transparency-design.md` section R2.

- **Decision TR-92: a link is "<tag>.<message>", and a shared input is
  named by its index.** A message link is recorded as the owner's tag
  and the message, as text (`eclipse.eclipseOutMsgs[0]`). It is
  `ENGINE_DEFAULT`, unless a field chooses it (the epoch links are
  FIELD `epoch_utc`, the density link of drag is FIELD
  `space_weather.atmosphere_model`). A spacecraft added to a shared
  model is the input with its index (`positionInMsgs[k]`,
  `scStateInMsgs[k]`). A call that adds something (`loadSpiceKernel`,
  `addSpacecraftToModel`) has one entry per call. Facet drag and facet
  SRP list one field path per facet. A value the build cannot set (the
  solar flux of SRP, `envMinReach`, the exponential atmosphere) is read
  back as `BASILISK_DEFAULT`. The tabular atmosphere rows and the WMM
  coefficients are not copied: the entry gives the file. **Why:** a
  link is a choice of the engine, not a number; the text form reads the
  same in the journal, the pipeline and the inspector; an index is the
  only name Basilisk gives a shared input.
- **Decision TR-93: power entries keep Basilisk's signs and units, and
  builders take the spacecraft index.** Each battery input is one
  `addPowerNodeToModel` entry, in the order of the calls (Basilisk
  gives no count to index them). A load is negative W. The transmitter
  and comms sinks start at 0 W as `ENGINE_DEFAULT`; the detail names
  the field that the ledger or the arbitrator applies during the run.
  The battery's charge is in W*s, from the W*h fields. The degradation
  model is PARAMETER and only the parameters it uses are recorded. The
  builders of `solar_arrays` and `data_handling` get an `sc_index`
  keyword (default 0) for the field paths. **Why:** the journal shows
  what Basilisk holds, so a reader can compare it with a message
  without a conversion; the index makes the paths right for each
  spacecraft.
- **Decision TR-94: a default gain is ENGINE_DEFAULT with its
  inputs.** mrpFeedback's K and P are FIELD `control_params.*` when
  the scenario gives them. Otherwise `engine.control_gains` scales them
  from the trace of the flight software inertia, and the entry is
  `ENGINE_DEFAULT`. Its detail gives the formula and the inertia's
  field paths (with the solar arrays when there are any). Units come
  from the control law (K N*m, P N*m*s, Ki 1/(kg*m^2), integralLimit
  s). A navigation error matrix is FIELD and lists each step or bound
  field in state order; without an error it is `BASILISK_DEFAULT`
  zeros. A message that no module owns (the factory configuration
  messages, the stand-alone `VehicleConfigMsg`) is named as such.
  `fsw.guidance_link` gives the guidance output of each mode. The plan
  executor's arbitrator and the optical and landmark navigation are not
  in this slice. **Why:** a reader must see that the gain was computed
  and from what. A FIELD entry would point at a field that holds no
  gain; `BASILISK_DEFAULT` would hide that the engine chose the value.
- **Decision TR-95: a seed names its chain; a factory value not given
  is BASILISK_DEFAULT.** A random model's `RNGSeed` is recorded in
  `initialize()` after `link_seeds`: FIELD `sim_settings.seed` with the
  model's name when derived, the sensor's seed for a flight software
  copy, else `ENGINE_DEFAULT` (a seed set before seeding, as in Monte
  Carlo and replay). Only models that draw random numbers are
  recorded; a build without `initialize()` has no seed entries. A
  wheel or thruster value that the scenario does not give is read back
  and is `BASILISK_DEFAULT` with the factory and its type; a factory
  switch that zeroes a value (`useRWfriction`, `useMinTorque`,
  `useMinPulseTime`) is named in the detail. A sensor noise not given
  is `ENGINE_DEFAULT` (the engine sets 0). The rules of the Python
  controllers are PARAMETER (`orbit_control.*`,
  `geo_station_keeping.*`, `roe_formation.*`); g0 and J2 are
  `ENGINE_DEFAULT`. The values that `orbit_maintenance` changes during
  the run are not build settings and are not recorded. **Why:** a
  reader can reproduce each seed; the factory, not the engine, chooses
  those values.
- **Decision TR-96: the journal's coverage is measured and held at
  100 %.** A slow test (`tests/test_build_journal.py`) builds each
  template that builds and requires a journal entry, of any source
  kind, for each attribute that the build sets. An attribute is a
  public data value of a module in the message graph, read as
  `pipeline.read_attributes` reads it. The build sets it when its value
  after `build(initialize=False)` is the same in two builds and differs
  from a fresh instance of its class; `RNGSeed` is read after
  `initialize()`, for the noisy models only (TR-95). Values with no
  stable default, values behind a pointer, per-step values
  (`_RUN_VALUES`, each with its reason) and copies of message payloads
  do not count; a Python module counts its own attributes that are not
  empty. An entry covers an attribute when it names its path, an object
  above it or an item below it. Each FIELD detail path must be a field
  of the scenario. The reads run in a child process that restarts
  after a crash (a read through an unset Basilisk pointer can end the
  process). Coverage of the 46 templates that build here (847 modules,
  3311 attributes set): 2762 of 3311 (83.4 %) before this slice,
  3311 of 3311 (100 %) after, in each template; sources FIELD 2154,
  PARAMETER 55, ENGINE_DEFAULT 372, BASILISK_DEFAULT 730. The gaps
  were the gravity bodies' display names, the wheel axes, SPICE's data
  path, the geodetic proxy, the facet count, the WMM file, the record
  intervals, the link gate, the ROE configuration, the disturbance
  recorder and optical navigation (template 30 was at 35.6 %); the
  engine now records them, and `build_optical_navigation` gets the
  keywords `sc_index` and `sun_link`. Template 31 (Eros) is reported
  but not asserted, because landmark navigation is not in the journal
  (TR-94): with the Eros files it has 20 of 44 (45.5 %). The child
  process writes its JSON lines to its own copy of the output and sends
  the output to stderr, because Basilisk's C code writes to the output
  too ("swig/python detected a memory leak", seen with template 31 in
  CI) through a buffer that can flush in the middle of its text. **Why:** the journal is useful only if it is complete.
  A measured share shows a new unrecorded setting at once, and the
  definition leaves out values that the build does not choose.

## See the pipeline, slices TR-R2-12 and TR-R2-19: the pipeline command, pipeline.json, the build summary and the field-usage map (2026-12-09)

Design `docs/developer/transparency-design.md` section R2.

- **Decision TR-97: the pipeline is one record, printed three ways and
  written once a run.** `engine/pipeline_export.py` makes the record of
  `pipeline.json` (format 1, schema `pipeline_export.SCHEMA`, ICD
  5.3.3.12) from `pipeline.snapshot`, `in_order` and `with_owners`: the
  scenario, the spacecraft, the counts, the tasks in execution order,
  the modules with their owners, the connections, the unresolved inputs
  and the journal (null when the build kept none). `spacemissionstudio
  pipeline` builds with `build(initialize=False)` and the journal on, so
  it runs nothing and has no seed entries (TR-95). It prints the record
  as text (one table in execution order with a spacecraft column), as
  JSON, or as DOT (a cluster per spacecraft, flight software rounded,
  unresolved inputs as dashed edges from "(no module)"); Graphviz is not
  needed. `run --out-dir` and `monte-carlo --case --out-dir` write
  `pipeline.json` from `ResultSet.pipeline`; a long run keeps its first
  segment's record; the app's saved runs do not keep it yet. The
  command-line run and the API run keep the build journal since TR-99
  (the lineage's `configured_by`), so their `pipeline.json` holds it.
  `initialize()` logs a one-line build summary at its end, at INFO,
  from the snapshot the results read later, so the graph is still read
  once a run; a Monte Carlo case logs it at DEBUG. Basilisk lists the
  eclipse's `positionInMsgs[0]` link only at the first graph call in a
  process, not in each simulation (TR-91), so template 14 has 40
  connections there and 39 later. **Why:** one record keeps the
  command, the file and the Pipeline page (TR-R2-13) the same; the
  summary at the end of `initialize()` sees the modules added after
  `build(initialize=False)`; one line per Monte Carlo case would fill
  Run › Log.
- **Decision TR-98: the field-usage map lists the journal's field
  entries by field path, with list indices as `[]`.**
  `scripts/build_field_usage.py` builds and initialises each template
  with the build journal, each data cache an empty folder, and writes
  `schema/field_usage.json`, which ships as package data. For each path
  of a `FIELD` entry's detail (the text before the note, TR-90), the map
  gives the module's class (a tag given as text stays the tag; a gravity
  body is `gravBody.{body}`), the attribute (list indices as `[]`), the
  unit, the other fields that set it with this one, and the numbers of
  the templates whose build sets it. Notes, values and tags are left
  out: they belong to one template. The other source kinds are left
  out: their detail is a name or a note, not a field path, so the
  default control gains are not linked to `inertia_kg_m2`. Template 31
  is not built, because it needs the optional Eros files; the file gives
  the reason. Keys and lists are sorted, one entry per line, and a test
  compares the file with what the script writes (about 6 s).
  `schema.fields.used_by` gives a path's entries and those of each
  object above it. 46 templates give 188 fields and 335 entries
  (70 kB). **Why:** one key serves every spacecraft, device and station,
  so the Inspector (TR-R2-20) can say which module attribute uses a
  field; a file that is the same with and without the optional data and
  the user's caches can be checked in every CI job.

## Timing limits in the tests: the best of three runs (2026-12-09)

The owner's request of 2026-12-09: the timing limits of the tests failed
CI and stopped a release. `docs/ui/TEST_CHANGES.md` ("The best of three
for the timing limits") lists each changed test.

- **Decision TEST-1: the best of 3 runs for timing limits** (owner,
  2026-12-09). A test that checks a time limit (design rule 6, 50 ms on
  the GUI thread, and similar) times an action it can repeat with the
  same result three times (`tests/timing.best_of`) and compares the
  shortest time with the unchanged limit. **Why:** on a shared CI runner
  another job can hold the processor during one sample (52.5 ms against
  50 ms on Windows stopped a release), but an action that is slow in
  itself is slow every time, so the best time measures the action and
  not the runner. An action that cannot be repeated in one process is
  timed once per fresh process, three processes; one that cannot be
  repeated at all stays one sample, with a comment saying why. Tests
  with a stricter guard of their own (the breakout re-timing, a median
  of five) keep it.

## See the pipeline, slices TR-R2-18, TR-R2-20 and TR-R2-21: Explain's Simulation section, the Inspector's Used by and the lineage from the journal (2026-12-09)

Design `docs/developer/transparency-design.md` section R2; the lineage
also section 5.3 item 3.

- **Decision TR-99: `configured_by` is the field and parameter sources
  of the series' module in the build journal, and the app runs with the
  journal.** The R1a table of fields per rule (TR-17) is gone. A
  series takes the `FIELD` paths (before the note) and the `PARAMETER`
  names of the entries of its module, of the module's parts (an object
  without a ModelTag that an entry names as its value: a gravity body)
  and of its task, in the order of the build, each once; a path inside
  another one is left out; an index of a spacecraft or a ground station
  is its name. Defaults name nothing. A computed series names the
  journal entries it reads (`configured_from`); `alternate_tags` give
  the other producer that a note names (the hub without simpleNav, the
  exponential or tabular atmosphere, the combined eclipse, momentum
  dumping, the mean-element formation control). A shared module leaves
  out the other spacecraft's paths; each module leaves out the other
  ground stations'. Without a journal `configured_by` is empty. The
  service gives its journal to `lineage.for_result`; the GUI run, the
  `run` command and `api.run` build with the journal (the worker sets
  `service.journal`, because a GUI test's double takes no keyword);
  `SimulationService` stays off by default (TR-88) and Monte Carlo
  cases and long-run segments stay without it. Measured: a build takes
  the same within 4 ms (templates 07, 26, 36); the lineage of 142
  series 12 ms; the golden outputs are the same with the journal on for
  every service, after the journal reads a device's params with
  `dict.get` (with `params.get` it noted the factory switches in
  `effective_defaults`: 20 of 54 golden tests changed). Against the
  table, the journal names what the build set on the module: the hub's
  mass with the propellant, no `enable_drag`/`enable_srp` on the hub
  (they configure the effectors), simpleNav configured only by its
  navigation errors (the table listed upstream modules), the eclipse
  without third bodies when only the central body shadows. Twelve
  series of the 47 templates have no entry: post-run results (the link
  margin without a gate, shading, the small-body distance) and landmark
  navigation (TR-94). Each eclipse module gets an `addPlanetToModel`
  entry, PARAMETER `dynamics.shadowing_bodies` (the call that adds its
  bodies, as TR-92), because a note is not read as a source.
  **Why:** the journal is what the build read, so the lineage cannot
  drift from the code; the module-level answer matches the design
  ("what configured the module") and the upstream stays in the
  pipeline and the deep trace.
- **Decision TR-101: Explain's Simulation section is a function of its
  own, fed by the last run's pipeline record.**
  `engine.scenario_explainer.simulation_summary(scenario, pipeline)`
  gives a `SimulationSummary`: the integrator, step, tolerances
  (adaptive integrators only, from `dynamics.integrator_*_tolerance`),
  recording interval and seed as (name, value, unit) rows for a
  `ValueSheet`; the tasks and the modules per spacecraft as rows for two
  `ValueTable`s, from the `pipeline.json` record (TR-97) of the last run
  (`ResultSet.pipeline`, given to the widget when a run ends); and the
  "Not modelled" list and notes for `NoteList`s. A record is used only
  when its scenario name and spacecraft list equal the current
  scenario's; otherwise a note says to run (or to use
  `spacemissionstudio pipeline`). The "Not modelled" list comes from the
  scenario's switches only (gravity degree, third bodies, drag, SRP,
  orbit only, gravity gradient, facets). `explain()` and
  `ScenarioExplanation` do not change. **Why:** the tasks and modules
  then agree with `spacemissionstudio pipeline` by construction; Explain
  stays Basilisk-free and cheap on every edit (a build loads SPICE
  kernels, seconds); a separate function, like `orbit_rows` and
  `tile_traces`, keeps the golden files, which record the explanation,
  byte-identical.
- **Decision TR-102: the Inspector's Used by table lists the field-usage
  map's entries of the field, one row for each module attribute.** It is
  a `ValueTable` titled "Used by" with the columns Module, Attribute,
  Unit, Set from (the usage path that sets the attribute, then the
  fields set with it) and Templates (runs of template numbers, such as
  "01-30, 32-47"). A field has at most 28 rows (`gravity.central_body`),
  and most have 1 to 10. That is a short list in a narrow dock, so it is
  a `ValueTable`, not a sortable `DataTable`. A field that no template's
  build uses shows the table with the note "No template's build sets
  this field." A spacecraft dialog's path is read below `spacecraft[]`.
  `field_usage.json` is read once and cached, so a focus change reads no
  file. **Why:** the simplest view of `used_by()` that follows design
  rule 4 and design rule 6.

## See the pipeline, slices TR-R2-13 to TR-R2-17: the Pipeline page (2026-12-09)

Design `docs/developer/transparency-design.md` section R2.

- **Decision TR-100: Run › Pipeline shows the run's pipeline.json record
  as a table.** `gui/pipeline_view.py` shows the modules of
  `ResultSet.pipeline`, the record of `pipeline.json` (TR-97) that the
  run worker makes. The page builds and runs nothing. It has one row per
  module: `#` (the execution index, the first sort), Spacecraft
  (`pipeline_export.owner_text`, the text table's rule: the spacecraft,
  `shared` or `-`), Class (its Python module on hover), Tag, Task, Rate
  [Hz] and Priority. Numbers are right-aligned and sort by value. The
  filter reads the spacecraft, class, tag and task in any case, after a
  250 ms pause in typing. A run that finishes or is cancelled fills the
  page, and opening a scenario clears it. A run shown from History does
  not change it (saved runs do not keep the record yet). Before a run
  the page shows "No pipeline yet" with Run. The tab is after Plan.
  **Why:** one record keeps the command, the file and the page the same,
  and reading it costs no build on the GUI thread (design rule 6); a
  build before the run is TR-R2-17.
- **Decision TR-103: Run › Pipeline › Graph draws the pipeline.json
  record as a lane graph.** `gui/pipeline_view.py` adds Table · Graph to
  Run › Pipeline; Table is the first view. Graph (`LaneGraph`, a
  `QGraphicsView`, no new dependency) draws the record of
  `ResultSet.pipeline` (TR-97, the same record as the table of TR-100).
  There is one lane per task in execution order. Each lane's modules go
  from left to right in execution order, and each module has its place
  in its own lane, not a global column. Each module shows its tag, its
  class and `FSW` for flight software. There is one line per pair of
  connected modules, with an arrow at the target, and a tooltip that
  lists each message. Neighbouring modules get a straight line, other
  modules of a lane get an arc that rises with its span, and modules of
  two lanes get a curve. Self-connections and inputs without a source
  module are not drawn. A selected module gets the focus ring, and its
  lines get the accent. All colours come from `theme.TOKENS`, and the
  graph restyles on `theme.on_change`. Ctrl+wheel, Ctrl++ and Ctrl+-
  zoom (0.25 to 2), and Ctrl+0 fits. The scene is built only when the
  graph shows. The filter and Copy apply to the table only.
  `lane_layout(record, keep)` is pure Python; `keep` is the hook for
  TR-R2-15 (one spacecraft at a time). **Why:** a lane per task shows
  the execution order and the rates in one picture. Places per lane keep
  the graph dense, because most templates run in one task. A build costs
  about 4 ms for a template and 29 ms for 300 modules (design rule 6).
- **Decision TR-104: the pipeline graph groups lanes by spacecraft and
  shows one spacecraft at a time above 300 modules.**
  `gui/pipeline_view.py` lays out one lane per owner
  (`pipeline_export.owner_text`) and task, the owners in the order of
  their first module. A Spacecraft chooser in Graph shows one spacecraft
  with the shared modules and those of no spacecraft
  (`one_spacecraft(name)`, the `keep` of `lane_layout`), or all
  spacecraft up to `ALL_LIMIT` = 300 modules; above that, "All
  spacecraft" is off and says why, and the graph opens on the first
  spacecraft. The Pipeline table makes its rows lazily (`LazyRows`, as
  Run › Events) and filters and sorts them itself. A record of 1000
  spacecraft (20,010 modules, 24,000 connections) takes less than 50 ms
  for each step on the GUI thread (fill, sort, filter, show the graph,
  choose a spacecraft, restyle), and `tests/gui/test_pipeline_view.py`
  checks this. **Why:** the shared modules feed every spacecraft, so a
  spacecraft's graph needs them. A scan for one spacecraft (4 ms) costs
  less than an index of the record (18 to 75 ms). 300 modules build in
  about 30 ms (TR-103), and the eager table of TR-100 took 2.2 s for
  20,000 modules.
- **Decision TR-105: the Pipeline page's module inspector shows the
  record and the journal, and links the bundled model pages.** A module
  chosen in the Pipeline table or graph shows in an inspector beside
  them (`gui/pipeline_view.py`, `ModuleInspector`): its facts as a value
  sheet, its parameters as built from the record's build journal
  (attribute, value, unit, source, origin), its messages with payloads
  and connections (at most 3 named, then "and N more"), and Open model
  page. `MODEL_PAGES` maps a class to the bundled `docs/models/` section
  that describes it, and a test checks each anchor and that the section
  names the module. A record without a journal (a Monte Carlo case,
  TR-88) says where the parameters are; a run of the app keeps the
  journal since TR-99. **Why:** one record keeps the page, the file and
  the command the same (TR-97). The app works offline, so the docs are
  its own model pages. A link only where a section really describes the
  module.
- **Decision TR-106: Run › Pipeline builds the scenario before a run, in
  a child process, only when the page shows.** While Run › Pipeline
  shows and no run is going, the editor's scenario is built without a
  run 250 ms after the last change, when it is not the scenario of the
  record shown (`output_provenance.scenario_sha256`).
  `gui/pipeline_process.build_record` builds it in a spawned child
  process with the build journal on and returns the `pipeline.json`
  record; `run_worker.PipelineWorker` waits for it on a QThread. A
  status line says whether the page shows a build before a run or the
  last run, and has Cancel, which ends the child at once. A run
  (`MainWindow._set_running`) holds the page and cancels a build that
  runs; a run's record replaces a build's. **Why:** Basilisk is not
  thread-safe and the SPICE kernel pool is one per process, so only a
  child process cannot touch a run that starts meanwhile, and only a
  process can be stopped part way through loading the kernels (seconds).
  Building only while the page shows keeps that cost away from users who
  never open it (design rule 6).

## The user manual window, redesigned (UI-57, 2026-12-09)

The owner found Help › User Manual hard to read and badly structured
(2026-12-09).

- **One chapter at a time, beside its contents.** The pane lists each
  `## N.` chapter, opened to its `###` sections; the one in view is
  highlighted. The chapter is shown in a column of
  `theme.READING_WIDTH_PX` (720 px), centred. The manual's own
  "Contents" chapter is left out: the pane replaces it. **Why:** a
  3,349-line page with its only navigation at the top lost the reader.
  720 px is about 90 characters of body text.
- **Qt's Markdown import, restyled through text formats**
  (`theme/manual_style.py`), not a `QWebEngineView` and not CSS.
  **Why:** no new dependency and no HTML to keep in sync. Qt's rich-text
  CSS ignores `line-height` and borders on single cells; the formats
  render them. A heading's `FontSizeAdjustment` is cleared, because the
  layout applies it over the pixel size.
- **One search field** filters the contents by heading and lists each
  section that has every word, with its chapter. **Why:** one place to
  type; a heading match comes first.
- **Never freeze:** a page is styled in steps of 200 blocks. The open
  window builds the other chapters in idle time. Screenshots are decoded
  and scaled in a worker at the screen's pixel ratio, in a place the
  layout has already reserved. Measured offscreen: open 31 ms, a chapter
  change 10-35 ms, an idle step ≤ 11 ms.
- **No new colour pair:** the page draws only pairs already in
  `tokens.CONTRAST_PAIRS` (`manual_style.PAIRS`).
- **Two Lucide icons** (`arrow-left`, `arrow-right`) from the recorded
  `lucide-static` 1.52.0 package, for Back and Forward.

## Firmware in the loop: the design (2026-12-09)

The owner asked for a way to test a user's own embedded C code against
a simulated device and spacecraft. The design is
`docs/developer/firmware-in-the-loop-design.md`. The owner accepted the
design on 2026-12-11 and answered its questions Q1 to Q7 (section 17)
"Yes, as proposed". The decisions below are its section 18; the slices
FIL-02 to FIL-43 are in `BACKLOG.md`. The work starts after release R2.

- **Decision FIL-1: compiler.** The order: the compiler that the user
  chose, then a compiler that the app finds, then the bundled one. The
  app looks for `$CC`, `cc`, `gcc` and `clang` on Linux, and for MSVC
  through `vswhere.exe`, `clang-cl`, `clang` and `gcc` on Windows. A
  probe checks each one. The bundled compiler is `zig cc`, pinned
  (0.17.1 or newer at FIL-03) and cut to the host target, in the `.deb`
  and `setup.exe` only. The exclusions: TinyCC (LGPL-2.1) and MinGW-w64
  GCC (GPL-3.0), by the dependency rule; LLVM's own release, because it
  has no C library on either platform. llvm-mingw is the fallback if zig
  fails FIL-03. **Why:** only zig compiles hosted C on both platforms
  with nothing else installed. It is MIT. It adds +46 MB and +51 MB (xz,
  measured).
- **Decision FIL-2: process model.** User code runs only in its own
  process, one process per device instance, behind the generated
  harness. It never runs in the app's process and never through
  `ctypes`. Timeouts, deadlines and kills work as in the SIL contract. A
  case result is Passed, Failed or Error. **Why:** crash and hang
  isolation. It is also true to the hardware, where each device has its
  own controller and static memory.
- **Decision FIL-3: contract.** Device interfaces are port profiles over
  SIL contract version 1 (`fil.<device>.v<N>.<Kind>`), with the new
  address `pipe:`. No new frame type. Version 2 is kept for several
  rates, variable-length ports and fault frames. **Why:** reuse; old
  exports keep running.
- **Decision FIL-4: interfaces as data.** One Python definition per
  device and version generates the C header, the stub, the glue and the
  ICD. A new version comes with any change to a layout, a unit or a
  meaning. Old versions stay. **Why:** one source of truth; the layout
  hash finds mismatches.
- **Decision FIL-5: units and types.** SI engineering units in `float`,
  with the unit as a name suffix. Raw counts where the device gives
  counts (the encoder). Fixed-width types only, with no padding.
  **Why:** embedded practice, and one layout on 32-bit and 64-bit
  targets.
- **Decision FIL-6: place in the app.** The tests are on **Reports ›
  Firmware** and run from that page. A closed-loop run is a **Run** in
  **SIL** mode, which lists the app's builds. **Why:** ux-audit U-18.
- **Decision FIL-7: builds.** A build reads a hashed snapshot in a
  sandbox, never the user's folder. Some flags are refused. Warnings are
  findings. A build key reuses an identical build. **Why:** a program
  always matches its source record.
- **Decision FIL-8: trust.** The app runs a program only if it built
  it, or if the user picked it with the SIL trust confirmation. For a
  program that it built, it checks the hash before the start. Nothing
  builds on open, on a file change or in the background. **Why:** the
  owner's rule that the app never runs code it did not build without
  saying so.
- **Decision FIL-9: files.** The scenario gets a section `firmware`,
  with a schema step from 9 to 10 (or the next free number) and an empty
  migration. The compiler choice is an app setting. The project file
  does not change. **Why:** limits are requirements; compiler paths are
  per computer.
- **Decision FIL-10: wheel plant.** The plant is Basilisk's
  `reactionWheelStateEffector` and `encoder` from the scenario's wheel.
  A motor-drive `SysModel` of SpaceMissionStudio's own adds an RL
  winding with back-EMF, an exact step solution, bus headroom and a
  current sensor. The bus voltage is a parameter or a profile in
  phase 1. **Why:** Basilisk has no electrical motor model, and the
  framework is not changed.
- **Decision FIL-11: timing.** A device task runs at the device rate,
  with one step of latency. In bench and closed-loop runs, the dynamics
  step of the run copy is the device period. The flight-software period
  must be an integer multiple of it. **Why:** Basilisk integrates the
  wheel at the dynamics rate.
- **Decision FIL-12: isolation.** On Linux, the harness sets its own
  resource limits before user code runs, and a network namespace is used
  where the kernel allows it. On Windows, a Job Object with
  kill-on-close. The pipe transport on both. The report lists the
  measures that were in force. **Why:** honest isolation, with no
  administrator rights and no new dependency.

## The User Manual restructured, tasks first (2026-12-11)

- **Decision DOC-50: the User Manual is restructured, tasks first.**
  The owner found the in-app manual badly structured (2026-12-09). It
  had chapters of about 30 to about 1,250 lines and lists four levels
  deep. It had an ASCII diagram and a table of links that the app
  cannot open. The help window shows one `##` chapter at a time with
  its `###` sections. So the manual now has 18 chapters of 18 to 386
  lines.
  Chapters 1 to 11 are tasks (install, first run, the window, build,
  run, results, check and trace, save, 3D view, Monte Carlo);
  chapters 12 to 16 give the detail of each scenario page and
  analysis; 17 is the glossary; 18 lists the documents that are
  online only. No fact is dropped and every screenshot stays. Lists
  have two levels at most; the diagram is a table. "Common questions
  and problems" is split into the chapters of their tasks, each under
  a heading that names the problem. The documents, the SUM and the
  app texts that named a section of the manual name the new chapter
  or section. 18 chapters, not 16 at most: chapters 13 to 16 follow
  the app's template categories. A merge gives pages of 350 to 550
  lines on two subjects.
  **Why:** a reader finds a task in the navigation pane, and each page
  is one subject.

## See the pipeline, slice TR-R2-22: the documents of R2 (2026-12-11)

- **Decision TR-107: the documents of R2.** The model page of the run,
  `docs/models/dynamics-run-control.md`, has the section "The
  pipeline". It gives the order of the modules, their owners and
  connections, the build journal and its four sources, and
  `pipeline.json`. It also gives the build summary, the Pipeline page
  and the field-usage map. `docs/models/explain.md` has "The
  Simulation section". The how-to is `docs/user-manual/see-the-pipeline.md`,
  listed in the how-to index, in `tests/test_writing_style.py` and in
  the How-to Guide after "Trace a number". The feature-access page has
  eight more rows, and `pipeline` is OK: no Backlog row is left. The
  definition of done's walkthrough has a row for a module and its
  settings. The User Manual's part came after its rewrite (#413), in
  the same pull request (#422): the Run area table of chapter 4 lists
  Pipeline, chapter 6 has "The pipeline of a run" and the build summary
  line, chapter 7 has "Read the pipeline" and chapter 8 has "Used by".
  With it, R2 is done (CI-4: one release then). **Why:** one task page
  for the user, one model page for the method; the records that list
  features and checks say what R2 added.

## Crashed test workers name their cause; timing tests run alone (SRelD K-44, audit 2026-12 CQ-01 and CQ-07, 2026-12-11)

The Windows CI job still lost a test worker now and then with no trace
(audit 2026-12 CQ-01; last on #424, job 149906063102, in
`test_thermal_views.py::test_the_page_is_tabs_that_fit_1280_by_720[dark]`).
Both Linux crashes of K-44 with a native stack were Qt fatal errors
("QThread: Destroyed while thread '' is still running", see "The
calculation report's worker" above). On Windows, Qt ends a process on a
fatal error with `__fastfail(FAST_FAIL_FATAL_APP_EXIT)` (exit code
0xC0000409; Qt's `qAbort`). No exception handler sees a fail-fast, so
faulthandler writes nothing, and on the hosted runner Windows Error
Reporting keeps no dump (decision K44-3, which saw the same with a
deliberate fail-fast). Qt's message goes to standard error, which
pytest captures and loses with the process. That is what every Windows
crash of K-44 showed: nothing. The uploaded evidence files also could
not be read where the crashes were studied (the artifact host is
blocked there); the job log could.

- **Decision K44-4: each pytest process with `SMS_CRASH_EVIDENCE_DIR`
  installs a Qt message handler once; a fatal message is written to the
  process's faulthandler file with every thread's Python stack before
  Qt ends the process.** Other messages go on to the handler before it,
  or to standard error as Qt's own handler writes them. The handler is
  removed at exit (`atexit`), before the interpreter is finalized.
  **Why:** the message names the cause (which object, which thread).
  One install per process, not one per test: pytest-qt's per-test
  handler swap crashed workers in October (`--no-qt-log`).
- **Decision K44-5: the xdist controller prints a section "crash
  evidence (SRelD K-44)" at the end of the run: each worker that went
  down, its exit code and what it means, its last tests and its
  faulthandler file.** **Why:** the job log is always readable; the
  artifact is not.
- **Decision K44-6: on Windows each pytest process attaches Sysinternals
  ProcDump to itself (`SMS_PROCDUMP`; `-mm -e -n 1`), and CI prints the
  native stacks of each dump with `cdb`.** The workflow downloads
  ProcDump from Microsoft and uses it only with a valid Microsoft
  signature. A deliberate fail-fast must leave a dump, and the job now
  fails if it does not (`scripts/windows_crash_evidence.ps1`). The
  Windows Error Reporting LocalDumps settings of K44-2 and K44-3 are
  removed; only `DontShowUI` stays. **Why:** a debugger sees a
  fail-fast and an unhandled exception before the process ends,
  whatever the runner does with Windows Error Reporting; a minidump
  with the stacks' memory (`-mm`) is enough for the native frames and
  much smaller than a full one (`-mp`, tried first, could not be read
  by `cdb` on the runner). A self-check that only warns was not read
  for three weeks (audit CQ-01).
- **Decision K44-7: a nightly workflow (`spacemissionstudio-crash-loop.yml`)
  runs the seven tests in which a worker crashed, each `--repeat 50`
  times in one process, on Windows and Linux, and the GUI tests on two
  Windows runners as CI runs them.** `--repeat N` is a suite option
  (`tests/conftest.py`); 1, the default, changes nothing. **Why:** a
  crash in about one job in thirty cannot be studied from pull requests
  alone.
- **Decision K44-8: before the one re-run of a job with a crashed
  worker, its evidence goes into K-44 (`CLAUDE.md`).** **Why:** a re-run
  that leaves no record hides the crash rate.
- **Decision TEST-2 (audit CQ-07): the tests that compare an action's
  time with a limit carry the marker `timing`; CI runs them alone
  (`-n 0`) after the parallel suite, in each shard.** The limits and
  the best-of-N measurement (TEST-1) are unchanged. **Why:** with
  `-n auto`, as many workers as processors share the runner, so even
  the best sample can lose the processor (CI: 55.8 ms against 50 ms on
  Linux, 42.8 and 46.3 ms of 50 for one step on Windows). Not changed:
  the status-bar test's pixel margin (already stated, 8 px, on
  2026-12-08) and the thermal page's waits, which already wait for the
  worker's state, not a fixed time (2026-12-08).
- **Decision K44-9 (the cause on Windows, found with K44-4 and K44-5):
  Run › Thermal's three workers (`_ThermalWorker`, `_StudyWorker`,
  `_PlotRenderer`) have no parent; `background_threads.start_detached`
  keeps each until its `finished`, waits for the thread to return, then
  lets it go, and each connection to the page is made with
  `connect_while_alive`.**
  The crash loop's GUI suite on Windows (PR #427, job 150002098879)
  logged "QThread: Destroyed while thread '' is still running", exit
  code 0xC0000409, in the teardown of
  `test_thermal_views.py::test_the_page_is_tabs_that_fit_1280_by_720[light]`:
  the theme was restored, the page asked for new pictures, and the page
  was deleted with its plot worker, a Qt child, still running. That is
  the test with the most crashes in CQ-01's list. The app has the same
  fault when a window closes while the page draws or solves. **Why:**
  the pattern of the Exports page's report worker (decision above,
  2026-12-08). Two new tests delete the page while its plot worker and
  while its Solve worker run (slowed by `monkeypatch`); both end the
  test process without the fix. Other pages whose workers are Qt
  children (`results_overview`, `reentry_section`, `run_history`,
  `fsw_workbench_widget`, `mission_view_widget`, `lifetime_widget`,
  `design_checks_widget`, `data_panel_widget`, `budget_widget`,
  `operations_editor`, `idm_import_dialog`, `plan_widget`,
  `scenario_explainer_widget`, `startup_fetch_dialog`) may fail the
  same way; no crash has named them yet. They stay under K-44 and the
  nightly loop.
- **Decision K44-10 (the same fault in the other pages): the workers of
  `run_history`, `fsw_workbench_widget`, `mission_view_widget`,
  `data_panel_widget`, `operations_editor`, `idm_import_dialog`,
  `scenario_explainer_widget` and `startup_fetch_dialog` (the dialog's
  worker) have no parent either; they start with
  `background_threads.start_detached`, and their connections to the
  widget go through `connect_while_alive` (or a method of the widget, not
  a lambda that holds it). A worker no longer calls `deleteLater` on
  itself or on its owner's behalf; the helper lets it go.** No crash had
  named these modules yet; they had the fault of K44-9 in the code, so
  the fix is made before a crash does (coordinator, 2026-12-11).
  `test_background_threads.py` deletes a widget while its detached worker
  runs: the process lives, the result goes nowhere, the worker is let
  go. **Not yet:** `results_overview`, `reentry_section`,
  `lifetime_widget`, `design_checks_widget`, `budget_widget`,
  `plan_widget` and `main_window` are files of the open fix PRs #428 and
  #429 (audit Phase 2 F1, F2); they get the same change after those
  merge. Until then they are the remaining part of CQ-01.
- **Decision K44-11 (the rest of CQ-01, after #428 and #429 merged,
  2026-12-12): the workers of `results_overview` (`_SummaryWorker`),
  `reentry_section`, `lifetime_widget`, `design_checks_widget`,
  `budget_widget`, `plan_widget` and the main window's project jobs
  (`ProjectJob`, File › Export Project... and Import Project...) have no
  parent and start with `background_threads.start_detached`, as K44-10.
  Their `deleteLater` calls are gone.** Two connections held the page in
  a lambda and are now methods of the page: the re-entry section's
  failure text (`_show_error`), and the Plan page's `done` (the page
  keeps it and calls it from `_job_done`, so a result that comes after
  the page is gone goes nowhere). The startup download's blocking
  helper (`maybe_run_startup_fetch`) no longer gives its worker the
  window as parent; it keeps the worker until `wait()`. **Why:** the
  same fault as K44-9; with these, no worker of `gui/` is a widget's Qt
  child (checked with a search of every `QThread` subclass and where it
  is made). `tests/gui/test_detached_workers.py` holds each worker at a
  gate, checks that it has no parent and is held by `start_detached`,
  deletes the page and lets the worker end. Without the fix each test
  fails at that check (an assertion, not a crashed test process). Not
  changed: `RunWorker` and `MonteCarloWorker`, which had no parent
  already and are held by the window (`_retire_worker`).
- **Decision K44-12 (the restyle crash, found 2026-12-12): an
  application style sheet is never set straight over another. The new
  `theme.set_app_style_sheet(app, sheet)` clears the sheet first, as
  `apply_theme` always did; `apply_theme` and every test fixture that
  puts a sheet back (`restored_theme`, `app_look` and nine fixtures of
  single test files) use it.** The crash: `restored_theme`'s teardown
  died at `qapp.setStyleSheet(saved)` (Linux SIGSEGV, jobs 150607585347
  and PR #435's 150706853104, `test_theme.py`'s style-sheet test;
  Windows access violation, job 150002098969, `test_json_view.py`).
  The native frames (PySide6 6.11.2, `libQt6Widgets.so.6` +0x276667,
  the same on CI and locally) are Qt's `updateObjects` under
  `QStyleSheetStyle::repolish`: when a sheet replaces another, Qt
  re-polishes every object in its style-rule cache, and that cache still
  held widgets that a theme switch had replaced and that the fixture's
  deferred-delete flush had just deleted. It happens only when the sheet
  before the test was not empty (an earlier test in the same process
  left one set), so a single test file never showed it. Reproduced every
  time: a sheet set, the main window made, `apply_theme`, deferred
  deletes, then the old sheet set straight back. An empty sheet first
  makes Qt drop the cache without reading it. **Why:** the app itself
  never swapped sheets directly (`apply_theme` cleared first), so no
  user path crashed; the helper keeps the rule in one place. The new
  `tests/gui/test_style_sheet_swap.py` runs those steps in a child
  process; with a direct `setStyleSheet` the child crashes.

## Run state and runs whose results are not valid (audit 2026-12, fix thread F1, 2026-12-11)

The December 2026 audit (`docs/audit/2026-12/AUDIT.md`) found that a run
that re-entered at its start showed a green "done" and `run` exited 0
(HF-01), that Re-run during a run froze the window (UX-01), and that the
stale banner and the run state were missing or wrong in several places
(HF-05, UX-05, UX-10). The owner approved the recommendations of HF-01,
HF-05 and HF-12 (2026-12-11).

- **"Results affected" is a property of a finding's rule**
  (`engine.findings.RESULTS_AFFECTED_RULES`: `run.reentry_stopped`,
  `run.reentry_after`, `run.small_body_impact`), not a new field on a
  run. **Why:** saved runs keep each warning's rule
  (`run_store.warning_rules`), so earlier runs get the right state with
  no file format change.
- **A distinct exit status 6 for `run`** when such a finding is there;
  the files are written as before. **Why:** a script must be able to
  stop; 3 means that no results were written, and 5 that a check of the
  command failed (owner, HF-01 decision (a)).
- **`validate` exits 5 for an initial state that cannot be flown**
  (`engine.findings.NOT_FLYABLE_RULES`), and the GUI asks **Run
  anyway?**, default No. `run` still runs it. **Why:** owner, HF-01
  decision (b): ask, do not block.
- **Three levels of warning in the window** (`engine.findings.level`):
  Results affected, Warning, Note (`NOTE_RULES`: no or predicted IERS
  data, a forecast or prediction of the space weather). The counts leave
  the notes out; the Log writes a note at INFO. Files and the command
  line keep every finding, with no level. **Why:** owner, HF-12: four
  routine warnings on every run made the count meaningless.
- **The Run length card is never dropped:** a run whose series have no
  sample shows 0 h, and the card says "Stopped at X of Y h" when the run
  ended more than 1 % and one sample before its duration (not with a
  mission sequence, whose length is its own). **Why:** HF-01; the slack
  is the last sample's distance from the end.
- **The stale and run-problems banners cover whole areas** (Results,
  Timeline, Reports), not a list of views. **Why:** HF-05; a new view in
  these areas gets the banner without a change here.
- **Re-run during a run starts nothing,** and an earlier run's thread is
  kept until it returns instead of `QThread.wait()` on the GUI thread
  (`_retire_worker`). **Why:** UX-01; the wait froze the window for the
  whole first run.
- **Deferred:** HF-05 (b), `scenario_matches_editor` in an export's
  provenance, goes with fix thread F5, which owns
  `output_provenance.py` and the export code.

## Stale analyses and typed numbers (audit 2026-12, HF-02, HF-03, HF-04, 2026-12-11)

- **An analysis page compares the scenario hash** (`gui/analysis_staleness.py`,
  `output_provenance.scenario_sha256`, the run provenance's hash) of the
  editor's scenario with the one it computed for. **Why:** the same test
  as the run views' stale banner, so undo back to the computed scenario
  makes the result current again. Measured under 1 ms for the largest
  template, and only while a page shows a result.
- **Not recomputed by itself:** the lifetime takes seconds and the
  sweeps minutes. The page shows the banner with its own button. **Why:**
  the simplest fix that removes the misread; an automatic recompute can
  follow where it is cheap.
- **Export, Save and Copy are off while a result is stale**, in place of
  a mark in the exported file. **Why:** a mark in the file changes the
  file format (decision HF-05 (b), F1); turning the button off changes no
  format and no export of a current result.
- **Plan and Thermal have no banner of their own.** Thermal is solved on
  a run, so it is stale when the run is: it gets the run views' banner
  (`MainWindow._apply_stale_banner`, with HF-05 in PR #428). The Plan page edits
  the operations section itself (pins, Fly, Replan), so a hash test marks
  its own edits stale; which edits make a plan stale needs its own design.
- **A typed out-of-range value is kept and is an error** (HF-03). A value
  from a file stays a warning: the file chose it. **Why:** a typed value
  out of range is a slip nobody chose to keep, so Run stays off until it
  is corrected. Keyboard tracking stays on: with it off, a value typed
  without Enter would not reach a run started by `Ctrl+R`.
- **"6,928" is refused, both readings named** (HF-04, the owner's
  decision 2026-12-11): a comma after one to three digits (not a lone 0)
  and before exactly three digits. Other commas stay decimal signs. The
  field keeps its value from before the edit, not the prefix typed on the
  way (6.92).

## Plots, exports and epoch (audit 2026-12, fix thread F5, 2026-12-12)

- **F5-1 Save PNG goes through a slot without parameters** (UX-03).
  PySide gives a slot with a parameter the button's `checked`, so
  `_on_save_plot_png(fmt="png")` got `False`. **Why:** the smallest fix;
  the new test clicks the button (CQ-10), as a user does.
- **F5-2 An uncaught exception is said in the window** (UX-03).
  `logging_setup` keeps its hook and calls listeners after it logs;
  `gui/feedback.install_uncaught_report` shows a toast and a status-bar
  line, "Something went wrong: ... The details are in the Log", at most
  one every 2 s and only on the GUI thread. **Why:** `logging_setup`
  stays free of Qt (the CLI uses it); a crash loop must not stack toasts.
- **F5-3 The epoch is read as UTC wherever it is shown** (HF-08):
  `schema.epochs.parse_epoch_utc` in the plots' subtitle and in the
  click on an epoch axis. **On leaving the Epoch (UTC) field**, an epoch
  with an offset is written as the same moment in UTC with `Z`, and a
  line under the field says what was typed (the owner's decision: rewrite
  and show the conversion). **Why on leaving, not on opening:** opening a
  file changes nothing in it; the run already converted the offset, so no
  result changes.
- **F5-4 A visible provenance footer on exported plot images, on by
  default** (HF-11, the owner's decision "yes, with a setting to turn it
  off"). Two lines under the plot: the scenario and its file, the run and
  its start (UTC), the app and Basilisk versions and the first 8
  characters of the scenario's SHA-256. Drawn by Plotly on a copy of the
  figure (`Plotly.toImage({data, layout})`) with a taller image, so the
  plot on screen does not change and SVG keeps the text as text. The
  image keeps the size Plotly gave it before (700 x 450 at scale 2) plus
  the band. Setting `export/plot_footer` in `settings.ini`
  (`gui/export_settings.py`). No footer for a result without provenance.
  **Not done:** "STALE" in the footer and `scenario_matches_editor` in
  the provenance (HF-05 (b)) need the run-matches-editor state, which
  `gui/main_window.py` holds; that file is another thread's now, so
  HF-05 (b) stays deferred to the thread that next changes it (F7).
- **F5-5 Blank plots are found by looking at them** (UX-06). One, two
  and four seconds after Plotly drew, the plot view is grabbed; when
  every pixel on an 8 px grid has one colour after the last check,
  Results › Plots shows a warning that names the new setting. **Why
  this test:** in the audit's Xvfb + llvmpipe set-up the page, the DOM
  and `Plotly.toImage` all work while the compositor shows nothing
  ("Compositor returned null texture"); only the pixels show it.
  Measured there: the grab had 1 colour with the default flags and 185
  with the fix; offscreen (CI) 185. **Fix:** Settings › Appearance ›
  "Draw plots without GPU compositing" (`appearance/software_plots`) or
  `SMS_SOFTWARE_PLOTS=1` adds only `--disable-gpu-compositing`, which
  was enough there (the audit's `--disable-gpu` is not needed). Off by
  default: a machine with a working GPU keeps it. Not checked on real
  Windows or Linux desktops; the Windows CI shards run the "no false
  warning" test.
- **F5-6 An event note is listed once and cleared with the result**
  (UX-16).
- **F5-7 An unreadable epoch skips the data-coverage check without a
  traceback** (X-02, in `_data_coverage_warnings` only; agreed with F6,
  which owns `engine/scenario_checks.py`). Validation already names the
  epoch.
## Help links to pages that are not bundled (audit 2026-12 BLD-03, 2026-12-12)

The December 2026 audit found that 86 links of the bundled help (83 in
the audit's count) ended at "read it in the SpaceMissionStudio folder",
which an installed user does not have. The audit's fix, approved by the
owner on 2026-12-11: map each page that is not bundled to its PDF and
section, and open the PDF; a test that every link of the help resolves
(`tests/gui/test_help_links.py`).

- **Decision HLP-1: a link resolves from where its page lives in the
  repository.** `help_dialog.link_target` takes the link's path from the
  bundled page's source (`USER_MANUAL.md`, `docs/models/<page>.md`), not
  from the copy in `spacemissionstudio/help/`. A bundled page opens in
  the window; a page of a PDF edition goes to its PDF; any other file
  gets its address on GitHub (`build_pdf_docs.GITHUB_BLOB`, as the PDFs
  link it), shown and not opened (the app works offline). **Why:** the
  model pages are bundled one folder down from `docs/models/`, so a
  link such as `../../USER_MANUAL.md` missed the bundled manual.
- **Decision HLP-2: `help/page_map.json` holds where each linked page
  is in the PDF editions.** `scripts/sync_help.py` writes it from
  `scripts/build_pdf_docs.py` and the Markdown sources: for each page
  that the help links to and that is not bundled, the PDF, the
  document's title, the chapter number and title or the annex, and the
  titles of the sections that the links name (by GitHub anchor). The
  wheel carries it (about 11 KB). **Why:** the installed app has neither
  the sources nor the build script; one list of PDFs stays in one place.
  Only linked pages and sections go in, so an edit elsewhere in the
  documents (a new test case in the SUITP annex, a heading of the SRS)
  leaves the map as it is; a test fails when the map is out of date.
- **Decision HLP-3: open the PDF, name the place, no page numbers or
  jump.** Where `pdf_documents.installed_folder` finds the PDFs, the
  link opens the PDF with the system's viewer, and the note under the
  page names the document, the chapter or annex and the section. Without
  installed PDFs (a wheel, a source checkout) the note names the same
  place and says which installers carry the PDFs; it names no file of
  the source tree (UI-43). **Why:** a named
  destination in a file URL is dropped by the Windows shell and by
  `xdg-open`, and a page number changes with each rebuild of the PDFs;
  the chapter and section titles are in the PDF's bookmarks and
  contents.
## Monte Carlo: adding cases never loads a received pickle (audit 2026-12 BLD-01, 2026-12-11)

The December 2026 audit found that `monte-carlo --add-cases` unpickled the
`run<N>.data` and message files of the batch folder. A batch folder is
often handed over with its scenario, so the scenario hash matches, and a
pickle can run code. Security analysis S-04 is corrected. The scenario
file does not change. The golden files are byte-identical.

- **Decision MC-53: the batch's cases come from its summary; the added
  cases keep their own message files.**
  - `add_cases` reads the batch's cases from `batch_results.npz`
    (`allow_pickle=False`) and `batch_results.json` only. It refuses a
    batch without a summary, and a summary that does not hold cases 0
    to N - 1 of the provenance. **Why:** the summary is the only record
    of the old cases that does not run code when it is read. The owner
    accepted on 2026-12-12 that a batch from an older version without a
    summary can no longer take cases (run it again with this version).
  - A refused batch (not of the scenario as it is, too many cases, no
    summary that holds its cases) raises `AddCasesRefused`, and
    `monte-carlo --add-cases` exits with status 1, as the manual says.
    Before, only the first two were status 1 (the CLI matched words of
    the message); a batch without a summary was status 3. **Why:** the
    manual already gave status 1, and a type does not break when a
    message is reworded.
  - When the added cases cannot be read for the summary, or cannot be
    moved into the batch, the addition fails (status 3) and the batch
    stays as it was: the added cases' files are removed and the summary
    and provenance keep N cases. Before, the cases moved in, the
    provenance said N + M and the summary kept N, so no later addition
    was possible. **Why:** the summary and the provenance must count the
    same cases, because the summary is the only source of the old cases.
    The cases can be added again.
  - `collect_batch` reads the added cases in `.adding-cases/` before
    they move into the batch, on the summary's time grid (`grid_s`).
    **Why:** these are the only pickles that this call wrote.
  - The added cases' message files go beside the batch's, as
    `<name>.added-<first case>.data`; `added_cases` in the provenance
    lists them (`message_files`). **Why:** joining them to the batch's
    files needs the batch's files unpickled. The owner chose this layout
    on 2026-12-12.
  - A summary row without data files (a batch made before MC-19) reads
    as "not recorded" (`case_data_files` gives None).
  - Not done: a keyed hash (HMAC) on each pickle the tool writes. **Why:**
    it stops a colleague from extending a batch made by another account;
    the audit recommends it for later.

## Validation and integrator accuracy (audit 2026-12, fix thread F6, SIM-01, SIM-02, SIM-10, SIM-11, 2026-12-12)

The owner approved the audit's recommendations (2026-12-12, "Do as per
your recommendations").

- **SIM-01: euler and rk2 stay listed, with a warning per integrator.**
  Measured as E3 (one day, 7000 km circular, two-body, against Kepler):
  rk2 130 km off at 10 s, 1.05 km at 1 s, 10 m at 0.1 s, 0.9 m at 0.03 s;
  euler 16 000 km at 10 s and 8 900 km at 0.1 s; rkf45 3.8 m at 60 s and
  2 cm at 10 s; rkf78 2 cm at 60 s. `step.low_order` flags rk2 above
  `checks.long_step_rk2_s` (0.03 s, about a metre a day, the order of what
  rkf45 gives at 60 s without a warning). `step.euler` flags euler at
  every step: no step this app accepts makes it accurate for an orbit.
  For rk2 and euler these replace `step.long`, which stays for rkf45 and
  rkf78. **Not done:** a tighter `dynamics.conservation_tolerance` for
  two-body runs. It would add run warnings to existing runs (a change of
  results status), and the pre-run warning already covers the case.
  (The rule id has no digit: the rules test finds ids by `[a-z_]` only.)
- **SIM-02: the planetary ephemeris span is checked in
  `Scenario.validate`** when a body other than the central body is
  tracked (`gravity.third_body_perturbers`). A run with the central body
  alone asks SPICE for no state from DE430 (`zeroBase` is the central
  body) and ran at 2700 in the audit, so it is not refused. The span,
  1550-01-01 to 2650-01-24 UTC, is a day or more inside the kernel's
  segments (1549-12-31 to 2650-01-25 TDB): SPICE reads dates before
  1582-10-15 as Julian (ten days later), and TDB is about a minute ahead
  of UTC. A test reads the installed kernel's DAF summaries to keep the
  constant inside it. A Mission Sequence can run past the Duration, so
  `SimulationService.check_stop_time` stops it at the same date (and at
  the small body's ephemeris end) with an error, as it does for the
  Earth orientation files.
- **SIM-11: a warning, not a refusal** (`orbit.inclination_range`, a
  plausibility check, any central body). Refusing would make existing
  files fail to load. In the GUI the editor also marks a file value
  outside the field's range, so Problems can show both lines for one
  value; they say different things (the field's range; what the run
  flies).
- **SIM-10: a warning and the provenance**, no snapping of the field.
  `SimSettings.effective_record_interval_s()` rounds up to whole steps in
  integer nanoseconds, as Basilisk's recorder does. `recording.rounded`
  says the interval used; the coarse-recording check now compares passes
  with that interval. `RunProvenance` gains `record_interval_s` and
  `effective_record_interval_s` (None in a record from before), shown in
  the provenance window's Run group. Snapping the field would change a
  value the user typed. The owner approved the two new provenance fields
  on 2026-12-12 ("Continue as per your recommendations", in answer to
  whether they may be added to the file).
## Run identity, history and Compare (audit 2026-12, fix thread F7, HF-06, HF-07, HF-10, UX-11, UX-17, HF-05 (b), 2026-12-13)

- **F7-1 A scenario says which study it is; its runs are found by that,
  not by its name** (HF-06). Schema 10 adds the optional `scenario_id`
  (32 hexadecimal digits, `schema.scenario.new_scenario_id`); the step
  from 9 only sets the version. The app gives a scenario without a file
  (New, a template, a customized template) an ID when it opens it; the
  first save writes it, so the runs made before the save go with the
  file. Save As of a file that holds an ID gives the copy a new one. A
  file without an ID opens unchanged and gets one when it is next saved.
  A run records the file it ran from (`"scenario_path"` in `run.json`, ""
  for none). `engine.run_store.belongs_to`: a run with an ID is the open
  scenario's when the IDs match; else, or while the file has no ID, a run
  from the same file is; a run of 2.25.0 or earlier (neither recorded) is
  matched by name, as before. The project export picks a scenario's last
  run by the same rule. **Why an ID and the file:** the ID follows a
  moved or renamed file; the file covers the runs made before the file
  had its ID. **Why the ID is left out of the scenario's SHA-256, the
  input differences, the change history and Undo:** it says which file it
  is, not what is flown; two copies that fly the same keep one hash, so a
  save never makes results stale. Older versions refuse a version 10 file
  ("upgrade SpaceMissionStudio"), as for every schema step; the templates
  change only on their `schema_version` line and
  `tests/data/scenario_hashes.json` is recorded again (94 values).
- **F7-2 Save As from a template or New names the scenario after its
  file** while the name is still the one it opened with (HF-06's "ask for
  a name"). **Why not a dialog:** the file dialog has just asked for a
  name; a second question for the same thing is friction. It is an edit,
  so Undo takes it back, and the status bar says so.
- **F7-3 Compare, Run › History and Results' Compare with name each
  run's file** (list line and tooltips; HF-06). No column was added to
  Run › History: its copy format stays.
- **F7-4 Pruning is never silent; a run can be pinned** (HF-07, the
  owner's decision: "notice now, pinning yes"). `RunHistory.pruned` names
  each deleted run; the main window says it in a toast (the oldest, and
  how many more) and a Log warning (each one). Run › History's **Pin** /
  **Unpin** writes `"pinned": true` into the run's `run.json` (a
  temporary file renamed over it); an unpinned run's file has no key, as
  before. A pinned run is never pruned and does not count toward the 20
  runs kept; the 2 GB limit counts it, but only unpinned runs are deleted
  for it. **Not done:** limits per scenario or as a setting.
- **F7-5 Compare shows what differs outside the scenario** (HF-10).
  `engine.run_comparison.environment` compares two provenance records:
  the app and Basilisk versions and whether Basilisk is the qualified one,
  each dependency's version, each reference data file whose SHA-256
  differs (the same file in another folder is the same; without a hash,
  name and size), the configuration file and each parameter it sets, and
  the plugins. Results › Compare has an **Environment** tab, the command
  line prints the list, and the comparison JSON (`compare --out`,
  Compare › Export JSON...) gets `environment_differences` (additive, the
  owner's decision).
- **F7-6 Inputs and Undo by their words and unit** (UX-11).
  `schema.fields.readable` gives a path as a label and a unit from the
  schema: the field's words without the unit ending, a few names as the
  forms write them (`_LABELS`, `_WORDS`), and where it sits ("Semi-major
  axis (my-sat › Orbit)", "km"). Compare › Inputs has a Unit column and
  keeps the path in the tooltip. **Why from the schema, not the live
  form:** Compare and Undo also name fields whose form is not built (a
  spacecraft dialog not opened).
- **F7-7 Recent scenarios name their folder and last save** (UX-17):
  Home on a second line; Open Recent adds the folder only to two files of
  one name.
- **F7-8 Exports of a run older than the editor say so** (HF-05 (b),
  deferred from F5-4). `ResultSet.scenario_matches_editor` is set by the
  main window while it shows the run (the stale-banner state);
  `provenance_record`, the PNG and SVG metadata and the image footer
  ("STALE: the scenario in the editor was changed after this run", first
  line) carry it, and Reports › Exports shows a line. The command line
  and the API leave the key out. **Not done:** CCSDS COMMENT lines (they
  come from `RunProvenance.summary_lines`, which has no GUI state).

## Firmware in the loop, slice FIL-02: the compiler finder (2026-12-11)

Design `docs/developer/firmware-in-the-loop-design.md` section 10.1,
decision FIL-1. Code `spacemissionstudio/fil/compilers.py`; Settings ›
Firmware.

- **Decision FIL-13: a chosen compiler that fails the probe is not
  replaced.** With a choice in Settings › Firmware, the app builds with
  that compiler or with none, and says why. Only an empty choice
  (automatic) takes the first compiler that passes. **Why:** a build
  with another compiler than the one the user named would give a
  program that the user did not expect.
- **Decision FIL-14: a link keeps its own name.** The search calls `cc`
  as `/usr/bin/cc`, not as the file that the link points to, and lists
  one program under two names once, under its first name in the order.
  **Why:** `ccache`'s links and `cc` act on the name that they are
  called by.
- **Decision FIL-15: the probe compiles and links.** The probe file
  uses `math.h`, `stdint.h`, `stdio.h` and `string.h` and is linked into
  a program with the base flags of design section 11.3 (`-lm` on
  Linux). It does not run the program. On Linux, zig builds for
  `<machine>-linux-musl` with `-static` (the owner's answer to Q3).
  **Why:** a compiler without its C library fails at the link, not at
  the first user build. The probe is the app's own code, so a run adds
  nothing.
- **Decision FIL-16: the time limits.** 20 s for each identification
  call, 60 s for the probe (the design's limit of one compile), 300 s
  for the probe of zig, which builds its C runtime at the first use
  (FIL-03 measures it). At a limit the whole process tree stops: the
  process group on Linux, `taskkill /T` on Windows. **Why:** a compiler
  driver starts `cc1`, `as` and `ld`; a stop of the driver alone leaves
  them running with the output open.
- **Decision FIL-17: where the files are.** The choice is in
  `~/.spacemissionstudio/fil/compiler.json`, the identifications in
  `~/.spacemissionstudio/fil/compilers.json` (per command, size and
  modification time of the executable), zig's cache in
  `~/.spacemissionstudio/fil/cache/zig`. The bundled zig is looked for
  in `<install>/compiler/zig/`, next to the private Python of the
  installers; slice FIL-22 puts it there. **Why:** the other per-user
  files (`network.json`, `author.txt`) are in the same folder; the
  probe and the choice need no Qt, so the command line can use them.
- **Decision FIL-18: the search runs only on request.** **Find
  Compilers** starts it, in a worker with Cancel; nothing searches at
  start or when the page opens. **Why:** the search starts programs
  (decision FIL-8: nothing runs in the background), and it takes 0.1 s
  to several seconds.
- **Decision FIL-19: Cancel stops the compiler that runs; the search
  worker has no parent.** (Decision FIL-19, not slice FIL-19.) The review
  of #424 (2026-12-12) found that a window closed during a probe waited
  30 s and then ended with "QThread: Destroyed while thread is still
  running". The worker was the page's Qt child, and Cancel acted only
  between two steps. Now the worker starts with
  `background_threads.start_detached` and its signals reach the page
  through `connect_while_alive` (decisions K44-9, K44-10). `fil.compilers`
  asks `cancelled` every 0.1 s while a program runs, then stops it and
  the programs it started, as at a time limit. The Visual Studio step on
  Windows (about 7 s) is not stopped: it runs `vcvars64.bat` through
  `cmd.exe`. **Why:** a probe can run up to 60 s (300 s for zig), and
  Cancel and a closing window must not wait for it.
- **Measured.** Linux container, GCC 13.3.0 and Clang 18.1.3: the first
  search took 0.57 s (two identifications and two probes), a later one
  0.11 s (the probes only). GitHub's `windows-latest` runner
  (2026-12-11, CI run 48762440262, job "platforms (windows-latest,
  2/3)"): MSVC 19.52.37029 found through `vswhere.exe` and
  `vcvars64.bat` in 6.70 s; its probe passed in 1.97 s.
  `test_msvc_is_found_through_vswhere_and_passes_the_probe` writes both
  values into the job's log. **Effect:** a search on Windows with Visual
  Studio takes about 9 s, almost all of it `vcvars64.bat`. It runs in
  the worker and only on request, so this is acceptable for FIL-02. The
  build (FIL-04) needs the same environment for each build: a cache of
  that environment per `vcvars64.bat` and its modification time is the
  first thing to measure there.
- **No User Manual text yet.** The chapter "Testing your own firmware"
  comes with slice FIL-24. The feature-access page links Settings ›
  Firmware to the design until then.

## Angles, frames and the LTAN helper (audit 2026-12, fix thread F8, 2026-12-12)

The December 2026 audit (`docs/audit/2026-12/AUDIT.md`) found mean
elements in a different angle range from the osculating ones (HF-09,
SIM-09), an LTAN helper off by the equation of time and the precession
(SIM-03), classical elements around other bodies that do not say they are
Earth-equator elements (SIM-07), altitude cards that do not say what they
are measured from (HF-13), and a ground map off the run's Earth-fixed
frame (SIM-12). The owner decided HF-09, SIM-03, SIM-07 and HF-13 as
recommended (2026-12-12). SIM-12 is display only.

- **F8-1. Mean RAAN, argument of periapsis and true anomaly in [0, 2 pi)**
  (`engine.service._mean_elements`), as the osculating set and the inputs.
  **Why:** owner, HF-09. Only the range changes; the golden baseline
  already compares wrapping angles modulo 2 pi, so only the Mission
  Sequence report values of templates 08 and 23 differed (34 files were
  rewritten with the wrapped numbers). The plots do not unwrap
  the angles and their axis titles do not give the range: that is plot
  code that fix thread F9 owns (`plot_categories.py`); left for later.
- **F8-2. The LTAN helper uses the mean Sun in J2000**
  (`engine.orbit_design.mean_sun_right_ascension_j2000_deg`): GMST
  (`erfa.gmst06`) less the mean Sun's hour angle at Greenwich, turned
  from the mean equator of date into J2000 by `erfa.pmat06`. **Why:**
  owner, SIM-03: LTAN is mean solar time, and the RAAN field is a J2000
  element. Checked against SPICE (ITRF93's Greenwich meridian at 12:00
  UTC) to 0.001 deg.
- **F8-3. The bundled templates keep their RAAN values.**
  `scripts/_generate_templates.py` has a frozen copy of the old formula
  (`_template_raan_for_ltan_deg`). **Why:** the owner's decision covers
  the helper's value, not saved files; a rerun of the generator must not
  move twelve templates' orbits and results. Their mean-solar LTAN is
  about 10:35 for the nominal 10:30.
- **F8-4. Elements around another body: a label, no new frame.** The
  Orbit page shows a note for a central body other than Earth; the
  inclination's help, the frame's tooltip, the manual's Spacecraft page
  and the glossary say the elements are EME2000 for every central body.
  **Why:** owner, SIM-07: "label now, frame option later" (a frame
  option is a file format change).
- **F8-5. "above equatorial radius" in the altitude cards** of Results ›
  Overview (and their traces). No geodetic figure. The Monte Carlo
  outcome titles stay "Lowest altitude" and "Highest altitude": they head
  the columns of a batch's exported tables, and a new header would change
  those files. **Why:** owner, HF-13: label only.
- **F8-6. The 3D View and the map use the run's Earth-fixed frame**
  (`engine.scene3d.earth_fixed_frames`: `operations.geometry.earth_dcm`,
  ITRF93's rotation from ERFA with the IERS files, IAU_EARTH without
  them, as `engine.service` chooses; the Sun from `erfa_sun`). The
  ground track, the stations' line of sight and the map's subpoints use
  the full DCM (`Scene.body_dcm_FN`); the globe mesh still turns about
  N's z by the angle of the frame's x axis. **Why:** SIM-12 (display
  only, no owner decision needed): the Earth rotation angle about J2000's
  pole was up to 21 km off in 2030; now within 0.005 deg of SPICE ITRF93.
  Not the run's recorded `dcm_PN`: a run records it only for some
  analyses, and the live view has none.

## Event timing and exported data (audit 2026-12, fix thread F9: SIM-04, SIM-05, SIM-06, SIM-08, HF-15, 2026-12-12)

The owner decided each fix as the audit recommended (decision cards,
2026-12-12).

- **Event edges midway between samples** (SIM-05, `engine.events.edge_times`).
  An event starts midway between the last sample off and the first on,
  and ends midway between the last on and the next off; at an end of the
  record, on that sample. **Why:** first-to-last sample made every
  duration short by one interval (Contact time −12 % at 30 s, −26 % at
  60 s; a one-sample pass 0 s). Midpoints need no other series and no
  model of the crossing, and each edge is within half an interval.
  Interpolating the crossing was the other choice: it needs the quantity
  behind each rule (elevation, sunlight), which burns, modes and
  thruster firings do not have. A burn's delta-V is still read between
  the samples outside it, so it does not change.
- **The resolution is a note on the card** (`Figure.note`, "each pass
  edge ±30 s"), not a figure of its own. **Why:** every Overview figure is
  a Monte Carlo outcome and a Compare row (decision MC-2); a resolution is
  neither. Contact time and Eclipse time carry it.
- **Restamped, not reordered** (SIM-06, `service.state_sample_times`).
  The eclipse, the solar panels and the battery's net power run before
  the spacecraft, so they read the state of the step before. Their
  series are stamped one step earlier. **Why:** moving the modules after
  the spacecraft would change SRP and power results; a second eclipse
  module for recording would double the work and could differ from the
  one that drives the forces. The battery charge keeps the tick's time:
  it is the charge after the step's power was added. The first tick's
  sample read the initial state (written at reset), so it stays at 0;
  recording every step, the second sample falls on 0 too and the first
  is dropped. A series thus ends one step before the run. Not changed:
  the atmosphere density, magnetic field, coarse sun sensors and power
  sinks read the state the same way (code reading); restamping them was
  not part of the decision and is left as a follow-up.
- **OEM segments at impulsive burns** (SIM-04). The Mission Sequence's
  `maneuver` and `lambert_transfer` tell the service each burn
  (`record_impulsive_burn`), which records it as three series:
  `<sc>.impulsive_burn.position_at_burn_N`, `velocity_before_burn_N` and
  `delta_v_N`. **Why series:** they are saved with the run, so an OEM
  written later from a saved run splits too, and a burn between two
  recorded samples still has its state. A burn before the first recorded
  sample (ahead of any propagate) is not a break in the record and is
  not kept. Not names ending `.position_N`: that suffix finds the
  spacecraft.
- **Access from the geodetic elevation** (SIM-08, `engine.geodetic_access`).
  A Python module per station re-publishes `groundLocation`'s access
  messages with `hasAccess` from the geodetic elevation of `r_BL_L`; the
  station's own `minimumElevation` is -90 deg. **Why:** every reader
  (recorders, pass events, comms pointing, the downlink gate) then uses
  the elevation the plot shows, with no Basilisk change; the other
  fields stay Basilisk's, so the link budget reads the same message.
- **A commented CSV header** (HF-15, `ResultSet.csv_comments`): `# `
  lines with the series and unit, `time_s` as TDB seconds since t0 with
  t0 in UTC, and the frame. Only with provenance: a hand-built result
  writes as before. The app's own readers skip `#` lines
  (`reproduction.series_rows`), so older bundles still compare.
  `events.csv` is unchanged: it has UTC columns already. The frame is
  named EME2000 everywhere, no longer "ECI". Not done: the CSVs that
  Results › Plots › Export all writes beside the images still have no
  header (`results_widget.py`, held by another fix thread); it is one
  call to pass `csv_comments`.

## Tests and records (audit 2026-12, fix thread F12, 2026-12-13)

Fix thread F12 takes the open test findings of the December audit (CQ-03,
CQ-06, CQ-09, CQ-13, CQ-14, CQ-16, CQ-17, BLD-10, SIM-13, HF-O1) and
three CI flakes seen while the earlier fix PRs merged. No computed value
changes; the golden files of the templates are unchanged.

- **F12-1. A time limit on every child a test starts.** The build-journal
  coverage child once hung on a Windows runner for 75 minutes. Each
  child now has 300 s (it takes about 10 s); a hang fails the test with
  the value the child read last and its stacks (faulthandler, 15 s before
  the limit). Every `subprocess.run` in `tests/` passes a `timeout`
  (600 s, 1800 s for CMake and CTest builds); `tests/test_test_rules.py`
  keeps it so. **Why a test, not pytest-timeout:** no new dependency, and
  a missing limit is found before CI.
- **F12-2. The Monte Carlo cancel test cancels once a run file is
  complete.** Basilisk's controller opens `run<i>.data`, then pickles
  into it, so a file is there before it is written. A cancel at the first
  file could stop the only case mid-write: no complete run, no summary
  (CI 2026-12-12, `test (2/2)`). The test now waits until a file's whole
  gzip stream reads back (nothing is unpickled). `finished_cases`, the
  GUI's progress count, still counts files as they appear (it can count a
  case still being written); not changed here (display, cost of reading
  every file at each poll).
- **F12-3. The qt_fatal probe destroys its thread with
  `shiboken6.delete`.** `del thread` destroyed the running `QThread` only
  when it came before the new thread entered `run()`: `run()`'s frame
  holds the wrapper. When the thread won, the probe passed ("2 passed",
  CI 2026-12-12). Reproduced with a 0.5 s pause before the `del`.
- **F12-4. C-9's docstring rule is a test with a list that only
  shrinks** (CQ-16). The 281 tests without a docstring today are in
  `tests/data/tests_without_docstring.txt`; a new test needs one, and an
  entry that got a docstring, was renamed or removed must leave the list.
  **Why a list:** writing 281 docstrings means reading 281 tests; the
  audit's fix was "add when touched; a meta-test".
- **F12-5. Rule C-7 against a committed baseline** (CQ-03).
  `compliance/complexity_baseline.json` lists the 61 functions above 15
  by `path::Qualified.name` (no line numbers, so moving code changes
  nothing). `metrics.py --check-complexity` (CI quality job) and
  `tests/test_complexity_baseline.py` fail for a function new above 15,
  one more complex than listed, and an entry that got simpler or is gone
  (`--write-complexity-baseline` writes it again). The same test fails
  when `compliance/metrics.md` lists other functions than the baseline or
  records a package size more than 10 % from today's: the record is
  rewritten as the code moves on.
- **F12-6. mypy on `schema/` and `engine/` with a baseline** (CQ-14).
  mypy 2.4.1, settings in `pyproject.toml` (`[tool.mypy]`, untyped
  packages as Any). The 519 errors of today are counted per file and
  error code in `compliance/type_check_baseline.json`;
  `compliance/tools/type_check.py` (a CI quality step, which installs
  mypy itself) fails when a count goes up or down. **Why counts, not
  messages:** a message changes with unrelated edits; a count per file
  and code is stable and still catches a new error. **Why not in
  `constraints-dev.txt`:** packaging is another fix thread's (F10); the
  version is pinned in the workflow and in `type_check.py`.
- **F12-7. A child that sent its result ends by itself** (CQ-13). The
  pipeline build and the reference-data read ended their child at once
  after its result arrived, so its exit handlers never ran and coverage
  lost everything the child ran (`pipeline_process.py` 53 %, its child's
  body unmeasured; 69 % with the change, locally). The parent now waits
  for the child to end (up to 5 s and 2 s; it ends in milliseconds), and
  ends it only after that. Cancel and a stop still end it at once. The
  Windows shards measure the modules with Windows-only branches and
  print their coverage in the log (combining it with Linux's would need
  the artifacts, which cannot be read where this was done).
- **F12-8. Long golden cases and a measured cross-library tolerance**
  (CQ-06). Templates 02, 18 and 45 are fingerprinted over their whole
  span (3, 14 and 110 days) in `tests/golden/long/`, marked slow. The
  audit proposed a second baseline written on Windows; no developer can
  write one without a Windows machine, and every intended result change
  would then need a CI round trip. Instead the golden test on another
  standard library warns how far each template is from the baseline
  ("golden spread": numbers beyond 1e-6 and the largest difference).
  Measured on this PR's Windows CI: 46 of the 50 fingerprints (long cases
  included) within 1e-6 of the Linux baseline; template 27 1.67e-6,
  template 36 1.31e-6, template 23 1.47e-5, template 41 1.35e-3. So on
  another library a template is now held to 1e-5
  (`CROSS_LIBRARY_DEFAULT_TOLERANCE`), template 23 to 2e-4, and templates
  41 and 21 keep 1 % (`CROSS_LIBRARY_TOLERANCES`; 21's switching
  controller moved 7.6e-4 between two Windows commits before). Three
  existing comparison tests that assumed 1 % for any template now name
  template 21 or 41; none is weakened. A new template is held to 1e-5 on
  Windows; if it is farther, the spread warning says by how much.
- **F12-9. CLI smoke tests and a series category table** (CQ-09). Every
  subcommand answers `--help`, each command that reads a scenario refuses
  a missing file with exit 1, and the commands no test ran (`plan` and its
  seven subcommands, `reentry`, `model-analyses`, `earth-orientation`,
  `generate-phasing-formation`) run once. `history` on a missing file
  says "no change recorded" and exits 0; left so (it reads the history,
  not the scenario). 23 recorded series have no plot category and are
  shown with the fallback display (raw name, unit unconverted: the
  disturbance torques, `earth.dcm_PN`, the impulsive-burn series, the ROE
  formation series, shading, `phasing_keeping.force`); a table test lists
  them and fails for a new one. Giving them categories changes the plots,
  so it is a change of its own.
- **F12-10. Smaller items.** CQ-17: the eccentricity and semi-major axis
  limits and the SIM-11 inclination warning at each limit and one step to
  either side (`e <= 1` instead of `e < 1` now fails). SIM-13: the
  planet-rotation note gives the re-measured figures (0.10 m for template
  01's orbit, rkf78, 10 s, one day; 0.03 m for e = 0.3 at 60 s). HF-O1:
  `scripts/capture_ux_audit.py` selected scenario-tree items with
  `show_view`, which takes widgets; it now selects them in the tree, as
  `capture_ui_screens.py` does (96 screenshots, exit 0). BLD-10:
  `compliance/performance.md` measured again on Python 3.14.
- **F12-11. The dialog test applies the theme on AppStyle whatever ran
  before.** `apply_theme` installs `AppStyle` (which grows a dialog to its
  wrapped text) only while no style sheet is set, which holds at
  application start. In the test process an earlier test can leave the
  theme's sheet set and a teardown can set plain Fusion under it; the
  dialog then never grew and `test_a_dialog_grows_to_fit_its_wrapped_text`
  timed out (Windows crash-loop workflow, 2026-12-14). Reproduced; the
  application itself is not affected, so the fix is in the test's
  `themed` fixture: clear the sheet with `set_app_style_sheet` (K44-12),
  then `apply_theme`. A new test sets up that state and failed before the
  fix.
- **F12-12. CI keeps the ITU-R P.676-13 Part 1 file in its Actions
  cache.** On 2026-12-14 itu.int answered some GitHub runners with a
  246-byte page instead of the file, on all four attempts (#440's test
  (2/2), job 151372838957), while other runners and this container got
  the right file. A checked-in fixture is not allowed: the ITU permits
  copies only with written permission (`docs/legal/DATA_TERMS.md`, D1).
  The repository's Actions cache is read only by its own workflow runs,
  so nothing is published. Each workflow that needs the file restores
  it (key with the file's SHA-256 prefix and the runner OS), downloads
  it only on a miss and saves it straight away, then checks size and
  SHA-256 with `load_part1`. Caches saved on develop reach every
  branch; a PR's own cache reaches only that PR. A test checks the four
  steps in each workflow.
- **F12-13. The style-sheet swap test's child skips Qt WebEngine's exit
  teardown.** In #442's SIL stress run (Windows, job 151391700981) the
  child process of `test_a_sheet_put_back_after_a_theme_switch_does_not_crash`
  ended with an access violation on the CrBrowserMain thread with no
  Python frame, so after its script had finished. This is the exit
  teardown F10 found in the release GUI smoke test (DLL detach of Qt's
  statics). The child now prints `restyled` and ends with
  `TerminateProcess` on Windows, `os._exit` elsewhere; the test checks
  `restyled` before the exit code. With `app.setStyleSheet` in place of
  `set_app_style_sheet` it still fails (segmentation fault, Linux,
  2026-12-14).
- **F12-14. The SIL stress suite job may run 120 minutes.** It runs the
  whole suite on one Windows runner. On 2026-12-14 its suites took 44 to
  83 minutes on #440 and 63 to 78 on #442 (F12's new tests add a few
  minutes); one #442 suite (job for head 7ef30fe, suite 3) was cancelled
  by the 90-minute limit at 95 % with tests still finishing, no hang in
  the log. The limit was inside the normal spread, so it goes to 120; a
  hung test still ends at the 600 s faulthandler timeout.

## UI consistency and comfort (audit 2026-12, fix thread F11: HF-14, HF-16, HF-17, HF-18, UX-07, UX-12, UX-13, UX-14, UX-15, UX-18, X-03, HF-09 plots, 2026-12-13)

The December 2026 audit (`docs/audit/2026-12/AUDIT.md`) found one
quantity in two units, untouched start values that look decided, a
status bar that hides the frames, a UI scale that stops at 150 %, a
reference-data fetch that hides its failures, two run-mode selectors, and
smaller gaps. The owner chose "All five as recommended" for HF-14, HF-16,
UX-12, UX-18 and X-03 (2026-12-13); the others are display fixes.

- **F11-1. One display unit per quantity** (HF-14, `gui/display_units.py`).
  Altitudes and heights show in km (ground station, model observers, the
  operation targets) and rates in deg/s (sensor and actuator parameters
  in rad/s, the initial body rate, the Sun-pointing spin rate). The
  scenario file keeps m and rad/s; the field converts. **Why:** owner. A
  value the user did not edit goes back to the file bit for bit, so
  opening and saving a file changes nothing. Not changed: reaction-wheel
  speed biases (rad/s, RPM is their own field), durations (CQ-12, F13).
- **F11-2. "To check" on Scenario › Overview** (HF-16). It lists the
  start values a new scenario took by default and the user has not
  changed: the epoch (2030-01-01T00:00:00Z) and the duration (one day).
  The epoch stays set. **Why:** owner; an empty epoch would stop every
  run. The default orbit is not listed: every template sets its own.
- **F11-3. The frames always show in the status bar; the top bar says
  the run state before the source** (HF-17). **Why:** the frame is part
  of every number; a narrow bar now cuts the file name, not the state.
- **F11-4. UI scale up to 200 %, with Restart now** (HF-18). Qt reads
  `QT_SCALE_FACTOR` only when it starts, so the new scale needs a
  restart; the button closes the window (which asks about unsaved work)
  and starts the app again. A scale set in the environment wins unless
  the app set it itself (`SPACEMISSIONSTUDIO_SCALE_FROM_SETTING`).
- **F11-5. The reference-data fetch says failures first and can be
  cancelled** (UX-07). Cancel takes effect between items: the file that
  downloads at that moment is finished, so no half-written file is left.
  The card stays with "Try again" and "Dismiss" while anything failed.
- **F11-6. One run-mode selector, beside Run in the top bar; the Reports
  area is "Exports"** (UX-12). **Why:** owner. The top bar's menu stays
  (it is beside the Run it changes and has the shortcuts); the Run
  area's segmented control is gone, and its page says where the mode is
  chosen. The area id stays `reports`, so saved layouts still open; its
  first tab is "All exports".
- **F11-7. Template 23 has budgets; template 22 says what it is**
  (UX-18, X-03). **Why:** owner. Template 23 ("the complete starter")
  gets a 150 kg mass and power budget with three modes, built the same
  way as template 38's; template 22's description names its models and
  the 2030 space-weather prediction. The golden fingerprints of 22 and
  23 do not change (the budgets are not simulated); their saved-text
  and scenario hashes do.
- **F11-8. Smaller fixes:** the Dashboard after a run without comms
  pointing offers only template 19 (UX-13); link buttons have the focus
  ring (UX-14); the space-weather source shows "Bundled with the app" /
  "Your own file" and saves `bundled` / `local_file` (UX-15); a bad epoch
  no longer shows Python's "Invalid isoformat string" (UX-15).
- **F11-9. Wrapping angles on plots** (HF-09, the part F8 left). The
  axis title gives the range: "(0 to 360)", or "(unwrapped, read modulo
  360)". RAAN and argument of periapsis are drawn unwrapped, as one line,
  when no step between samples is a quarter turn or more; the hover and
  the readout still give 0 to 360. **Why:** a slow drift through 360
  was two broken lines at the top and bottom of the plot. The true
  anomaly is never unwrapped (it would climb a turn each orbit), nor is
  a noisy angle (a near-circular orbit's argument of periapsis), where
  the direction of a step is a guess. Display only: the series, the CSV
  and the reports keep [0, 360).

## Deferred audit items (audit 2026-12 follow-up: HF-02 Plan, HF-05 own windows, HF-15 plot CSVs, 2026-12-14)

Earlier fix threads left three parts of approved findings open. The owner
gave standing permission to finish open audit work (2026-12-13), taking
the audit's recommendation where a choice comes up.

- **DA-1. Run › Plan shows the stale bar** (HF-02, `gui/plan_widget.py`).
  The page keeps `plan_key` of the scenario the plan was made for
  (`Planning.scenario`, the run provenance's hash) and shows
  `StaleAnalysisBanner("Plan")` while the edited scenario differs; Save
  plan and Export are off with the reason, as Save and Export are on the
  other analysis pages. **Why:** the audit's fix for HF-02. The page's
  own Lock and Unlock change `operations.locked`, but the plan shown has
  them already, so the key moves with them when the plan was current; a
  drag and Delete re-plan or check the plan shown again. Fly, Replan and
  Robustness stay on: they use the scenario as it is now, which is what
  a what-if after a change asks. A plan opened from a file has no
  scenario to compare with: no bar.
- **DA-2. The views of a run carry both banners into their own window**
  (HF-05, `gui/main_window.py` `window_banners`). The 3D View, the Map
  and Run › Thermal each get a stale-results and a run-problems banner
  at the top of their own layout, hidden while docked and shown from the
  same state as the main window's pair whenever the view is in its own
  window. **Why:** a view in its own window is the same widget (no
  wrapper, `gui.breakout`), so the banner has to be in the view; the
  main window's pair sits above its work area. Budgets is not a view of
  a run; its Propellant page has its own bar (HF-02). Show problems
  from such a window brings the main window to the front.
- **DA-3. The CSVs of Results › Plots › Export all start with
  `csv_comments`** (HF-15, `gui/results_widget.py`). **Why:** the owner
  decided a commented header "in each CSV" (2026-12-12); F9 left these
  out only because another thread held the file. The comments are taken
  with the series when the export starts, so a page that changes during
  the export does not mix runs.
- **DA-4. Left deferred, with the reason.** The one-step lag of the
  atmosphere density, magnetic field, coarse Sun sensor and power-sink
  series (SIM-06's note): the audit asked only to check them and gives
  no recommendation, and restamping changes output timestamps, so it
  needs a decision. SIM-07's body-equator element frame: decided "frame
  option later". BLD-01's HMAC: decided "later". The F13 refactors are
  their own wave.

## Packaging, dependencies and data licences (audit 2026-12, fix thread F10: BLD-02, BLD-04 to BLD-09, BLD-11 to BLD-14, X-01, X-04, HF-O5, 2026-12-13)

The owner gave standing permission on 2026-12-13 to finish the open audit
items without asking, taking the audit's recommendation where a decision
was open. BLD-14 and X-01 were open decisions; both follow the
recommendation.

- **PKG-Q02-1: a package carries only data whose licence allows
  redistribution** (owner's rule, Q-02, 2026-12-11). Left out: CelesTrak
  `SW-All.txt` and NASA MSFC's solar-cycle prediction (wheel and
  installers), and Basilisk's GGM03S, GGM2B, both albedo maps and the
  three atmosphere tables (installers). **Why:** no page of these
  publishers states a redistribution term (`docs/legal/DATA_TERMS.md` D2,
  D4, D6); the CelesTrak permission quoted in the data README is not on
  any CelesTrak page. **How:** `packaging/legal/licences.py`
  (`unclear_data_files`) reads the list from `components.json` (every data
  set marked `open` without `waived_by`), so the list and the gate cannot
  drift; `bundle_python.leave_out_unclear_data` deletes those files and
  the manifest names them (`data_files_left_out`). The gate fails on
  `open` as well as `restricted`; `--allow-open` is there for a local
  look. The repository keeps its copies as test fixtures.
- **PKG-Q02-2: the MSFC prediction is fetched with the space weather
  file.** `spaceweather.fetch_msfc` reads NASA's solar-cycle page, takes
  the newest `*f10-prd.txt` link, checks it with the same reader a run
  uses, and keeps it under the cache's `msfc/` folder with a manifest.
  **Why:** a package without the MSFC table would run every month past
  NOAA's monthly forecast on the mean-cycle fallback. Instead a run that
  needs MSFC days and has no table stops with the fetch command. Not done:
  a checkbox of its own in the start-up card (`www.nasa.gov` is listed
  under the space weather purpose).
- **PKG-X01: `gui [scenario]`, `%f` and an Open-with entry.** The Windows
  setup program registers a ProgId under HKCU and adds it to
  `.json\OpenWithProgids`; it does not take the default handler for
  `.json`, which many programs use.
- **PKG-BLD14: the October audit moved to `docs/audit/2026-10/`** with a
  superseded note and an index (`docs/audit/README.md`), not deleted:
  `HISTORY.md`, the SRelD and H05 cite it.
- **PKG-BLD06: the build tools have their own hashed constraints**
  (`packaging/constraints-build.txt`, `hash_constraints.py --build-tools`).
  The wheel build installs them into a temporary environment with
  `--require-hashes` and builds with `--no-isolation`. **Why:** an isolated
  build fetches `setuptools` unpinned at build time.
- **PKG-BLD09: Actions by commit SHA, with the tag in a comment.** The
  SHAs come from this repository's own CI logs. Dependabot (weekly,
  grouped) keeps them current. `tj-actions/changed-files` and
  `pre-commit/action` are only in upstream Basilisk's disabled workflow
  and stay on tags.
- **PKG-BLD12: prune by name, link duplicates.** Qt `.qm` translations,
  Basilisk `.a` files, bokeh and tornado go (a test checks that the app
  imports none of them). On Linux, identical `.so` files in one folder
  become links to the longest name. The licence gate claims a link by its
  own path, not its target.
- **PKG-X04: a session check in `tests/conftest.py`** stops the run once,
  status 4, with the install commands, when the NAIF kernels are not
  cached or `PySide6.QtGui` cannot load. It runs on the controller only
  (not on xdist workers). `SMS_TESTS_WITHOUT_SUPPORT_DATA=1` skips it.
- **PKG-HFO5: known hashes for the four SPICE kernels**, checked once per
  file and process; a mismatch is a warning, not a refusal, because NAIF
  may republish a file. Not done: the upstream report to Basilisk.

## Windows timing tests hardened (audit 2026-12, F12 follow-up, 2026-12-14)

Three tests failed once each on loaded Windows runners during #440's CI
and passed on a re-run; a fourth (F12-13's own) timed out once.

- **F12-15. A coverage-child read that runs on is left out like a
  crash.** `test_build_journal`'s fresh child stopped at 300 s inside one
  `getattr` of a freshly made `GravityGradientEffector` (`m_SC`, never
  set; platforms 3/3, job 151646494297). Such reads already crash at
  times and are then left out. The child is now stopped when neither the
  path it reads nor its output has changed for 120 s, and starts again
  without that path, with a warning (the limit runs from the child's
  first read; imports and a first build get the same 120 s before it).
  A stall before the first read, or a
  call longer than 1800 s in all, still fails the test. Faulthandler dumps
  the child's stacks every 60 s.
- **F12-16. The crash-loop and SIL stress workflows run the timing tests
  alone.** Both ran them among the `-n auto` workers, so
  `test_1000_spacecraft_stay_responsive` measured 51 to 58 ms against its
  50 ms rule (jobs 151645243125, 151644832730). As in
  `spacemissionstudio.yml` (CQ-07), the parallel run leaves them out and
  a step runs them with `-n 0`; the limit is unchanged. A test checks
  every workflow (`tests/test_workflow_timing_tests.py`); the
  newest-dependencies workflow leaves them out on purpose.
- **F12-17. The stale-analyses tests wait up to 300 s for a worker, and a
  failed estimate fails at once.** Template 22's lifetime did not finish
  within 120 s in the same loaded job as F12-15 (it takes about 14 s
  locally). The End of Life waits now stop when the worker ends and show
  the page's message when there is no estimate.
- **F12-18. The style-sheet swap test says where its child hung.** It
  timed out once at 300 s (Windows GUI suite, job 151606535070) without
  output. The child now dumps its stacks every 60 s, and a timeout shows
  what it printed and those stacks. The limit stays 300 s until the cause
  is known.
- **F12-19. The detached 3D View's live-run test no longer races its
  run.** `test_a_live_run_goes_on_in_the_3d_view_s_own_window` ran 0.1
  day at 1000× real time (8.6 s); on a loaded runner the page took longer
  to load and the run had ended before the LIVE check (#445's SIL stress
  suite 3, job 151796176536). It starts at 10× (864 s), goes to 100× once
  the page is ready and to as fast as possible once LIVE is seen; a
  change of pace applies during a run. Its checks are unchanged.
- **F12-20. A fresh object's state pointers are not read at all.** The
  members that point to Eigen matrices (`Eigen::MatrixXd*`, or lists of
  them) point into the spacecraft's states only after `linkInStates`; in
  a fresh object they hold whatever memory had. Reading them crashed,
  ran on (F12-15's `GravityGradientEffector.m_SC`), or once gave three
  equal garbage matrices that passed for a default, so the build's
  `ThrusterDynamicEffector.inertialAttitudeProperty` counted as a setting
  without a journal entry (#445's SIL stress suite 6, job 152025615578).
  The fresh walk now leaves them out, by class, from Basilisk's headers
  under `src/` (`_eigen_pointer_members`). They read as `_UNSET`, as a
  crashed read did, so no check is lost. Without the sources (an
  installed copy) the walk is as before.

## Structure refactors (audit 2026-12, fix thread F13, 2026-12-14)

The last wave of the December 2026 audit: code structure, no result
change. The owner gave standing permission to finish open audit work
(2026-12-13), taking the audit's recommendation where a choice comes up.
Every template gives bit-identical series, warnings, build journal and
pipeline before and after these moves (each series' time and data bytes
hashed, run with the golden test's span and home).

- **SR-1. `SimulationService.build` is a sequence of private steps**
  (CQ-02, `engine/service.py`). The method of about 1,500 lines
  (complexity 155) calls one `_build_*` method per section that its own
  comments named; one spacecraft is `_build_spacecraft`, itself a
  sequence of steps. `_BuildContext` and `_SpacecraftBuild` (dataclasses)
  carry the values the steps share; each step reads the fields it needs
  into locals of the old names, so the statements moved without change.
  `_extract_results` (complexity 66) is split the same way into
  `_add_*_results`. No step is above complexity 15. **Why:** the audit's
  fix, "split along its own section comments into private builders". One
  PR, not one per section: the bit-identical check covers every step at
  once, and the build journal test covers every attribute. With #442's
  ratchets: `complexity_baseline.json` and `compliance/metrics.md` lose
  `build` (156) and `_extract_results` (66); the mypy baseline goes from
  519 errors to 442. `service.py` has 26 more `union-attr` (a step reads
  `self.scSim`, which mypy narrows only inside the method that set it)
  and 81 fewer `attr-defined`, among others; the shared fields that hold
  Basilisk objects are typed `Any`, as the locals they replace were.
- **SR-2. One writer of a run folder** (CQ-05, `engine/run_folder.py`).
  `write_run_folder` writes the series CSVs, `provenance.json`, the
  scenario as run, `events.csv`, `trace.json`, `pipeline.json` and
  `command_summary.csv`; `cli.py` and `reproduction.export_bundle` both
  call it. The app's bundle gains `pipeline.json` and, when Mission
  output still holds the summary of the run shown
  (`MissionOutputWidget.summary_of`, the same result object),
  `command_summary.csv`. A run reopened from Run › History has no summary
  kept, so its bundle has none, as before. What only the command line
  writes (OEMs, the calculation report) and `reproduce`'s own output
  folder stay as they were. **Why:** the audit's recommendation (decision
  "yes: the GUI bundle gains two files"), taken under the standing
  permission. `reproduce` already leaves `command_summary.csv` out of the
  series it compares, and it compares only CSVs, so an older bundle and a
  new one reproduce the same.
- **SR-3. Dead code removed; test-only functions kept with a reason**
  (CQ-11). Deleted, never called: `engine/deep_trace._module_objects`,
  `gui/results_widget._clicked_x`, `engine/ccsds_adm.aem_from_result`
  (it also wrote `EARTH` as the centre of every body). The 17 functions
  that only tests call stay: they are reference computations that tests
  check the product against (`roe.secular_j2_rates`, `burn_effect`,
  `minimum_in_plane_dv`, `opnav.position_from_circle`,
  `landmarks.landmark_count_in_view`,
  `brightness.lambert_sphere_magnitude`), readers of what the product
  writes (`output_provenance.png_provenance`, `pipeline.has_output`,
  `trace_export.traces_of`) or test hooks on widgets
  (`trace_affordance.icon_of`, `ground_map_widget.from_pixels`,
  `workspace_panels.model_problem_spacecraft`), like the `sil/contract`
  encoders the audit already left out. Five are features not wired
  (`spaceweather.validate_file`, `whatif.plan_with`,
  `monte_carlo_statistics.statistics_traces`,
  `orbit_ic_widget.describe_orbit`, `results_widget._empty_state_html`):
  wiring one changes what the app does, so each waits for work on its
  feature. **Why:** deleting them would delete their tests too, and the
  hard rules keep every test.
- **SR-4. One copy of each shared helper** (CQ-12). `engine/attitude.py`
  holds the MRP conversions (`mrp_to_dcm` for many sets, `mrp_to_dcm_one`
  and `dcm_to_mrp` for one); `scene3d`, `analyses/run_geometry` and
  `opnav` import them under their old names, the statements unchanged, so
  no result moves by a bit. `hashing.file_sha256` replaces seven copies
  (`dependencies`, `earth_orientation`, `small_bodies`,
  `gaseous_attenuation`, `scenario_files`, `model3d.model`, `sil.runner`,
  and the import status of `schema/scenario.py`).
  `gui/widgets.precise_spin` is the one number-field factory; each form's
  `_spin` keeps its own default decimals and calls it, so no field
  changes. **Left open:** the three duration formats ("1.5 h", "90.0
  min", "1 h 30 min"). One format changes text the app shows and the GUI
  tests' expected strings, which the hard rules allow only with the
  owner's choice of format; the audit names no format.
- **SR-5. The mesh cache keeps only the newest version of a file**
  (CQ-15, `model3d.MeshCache`). Reading a file that changed on disk drops
  its older versions and every part read from it. **Found on the way:** a
  part's properties were keyed by the file's path only, so after an
  edited `.obj` was saved, the checks' long-lived cache kept the first
  version's mass properties for that part. Dropping the parts with the
  old version fixes that too; it changes no run (a run derives its model
  with a fresh cache).
- **SR-6. `MainWindow` is five mixins along its own seams** (CQ-08,
  `gui/main_window.py`). `LayoutMixin` (areas, panels, menus, docks),
  `ExportsMixin`, `DocumentMixin` (open, save, undo, history),
  `RunViewsMixin` (the result views a run fills) and `RunMixin` (start,
  progress, end of a run) are each a module `gui/main_window_*.py`;
  `main_window_support.py` holds the module constants and helpers, with
  the logger's old name. `MainWindow` keeps its constructor and what ties
  the parts together. The methods moved without change, so every signal
  connection and attribute is the same. **Why:** the audit's
  "pure moves along existing seams". Mixins, not controller objects: a
  controller would change every `self.` in the moved code and the tests'
  way to reach it. Tests that replaced a module global (`show_toast`,
  `RunWorker`, ...) now replace it in the module that uses it (logged in
  `docs/ui/TEST_CHANGES.md`).
- **SR-7. Import structure: the two large cycles broken, the rest
  listed and checked** (CQ-04). Moves, each re-exported from its old
  place so no caller changes: `Finding` and the rule tables to
  `schema/findings.py` (the scenario's validation raises them; engine
  modules keep importing `engine.findings`, the same objects);
  `ScenarioValidationError`, the check helpers, the name rules and
  `CURRENT_SCHEMA_VERSION` to `schema/base.py`, so the schema's section
  modules no longer import `schema.scenario` back;
  `rename_in_value_marks` to `schema/references.py`; the device values an
  IDM-CIC import record compares (`device_import_values`) from
  `idm_devices` into the schema, which checks the records;
  `value_mark_records` to `engine/value_consequences.py`, the module it
  called back (two tests now import it from there); the initial-state
  set-up of a run (`_orbit_ic_to_rv`) to `engine/initial_orbit.py` and the
  service's two errors to `engine/service_errors.py`, so `lifetime` and
  `propellant_budget` no longer import the service. The 13-module schema
  cycle is now 7 modules and the 10-module engine cycle 2.
  `tests/test_import_layers.py` reads every import (also inside
  functions) and fails on a cycle or an upward import from `schema/` or
  `config/` that is not in its lists; a broken one fails too, so the lists
  only shrink. **Left:** `schema.operations` checks that an activity's
  equipment is mounted with a boresight, which only `model3d.equipment`
  can place (the audit's "check registry" would turn that check into a
  hook, a behaviour change); `engine.long_run` and `engine.service` call
  each other by design (the audit's "inject the plan executor" named an
  import that is no longer there); seven small cycles of two to four
  modules, each through a local import of a sibling. **Why:** pure moves first,
  as the audit asks; the test keeps it from growing back. The C-7 and mypy baselines
  follow the moved code: the same functions and the same 442 errors,
  under their new modules' names.
- **SR-8. `schema/scenario.py` and `cli.py` split along their sections**
  (CQ-08). Out of `schema/scenario.py` (4,901 lines, now about 3,540),
  each re-exported from it so every import stays valid:
  `schema/model.py` (the 3D model records), `schema/formations.py`
  (phasing keeping, ROE formations, optical and landmark navigation),
  `schema/records.py` (value marks, import and preset records) and
  `schema/base.py` (SR-7). `scripts/build_field_help.py` and
  `compliance/tools/build_icd_schema.py` read the new modules too; what
  they write is unchanged. Out of `cli.py` (3,559 lines, now about
  1,830): the package `spacemissionstudio/commands/` with one module per
  command group (`monte_carlo`, `design`, `planning`, `analyses`,
  `generators`) and `support` (the exit statuses and the helpers the
  groups share). `cli.py` keeps `main`, the run, data and exchange
  commands, and `build_parser`, which is now one `_add_*` function per
  group, called in the old order: every command's `--help` text is the
  same (hashed before and after). `spacemissionstudio.cli` stays a
  module, so `python -m spacemissionstudio.cli` and the entry point are
  unchanged. **Left:** the Monte Carlo records stay in `scenario.py`:
  tests replace `DISPERSION_QUANTITIES` and its neighbours in that module,
  and a move would make those replacements miss. `Scenario.validate` and
  `SpacecraftConfig.validate` keep their length; splitting them is a
  change of the validation order's code, not a move.
- **SR-9. GUI tests reach the handler through its control, ratcheted**
  (CQ-10). The 26 direct calls of a list's `_on_add` / `_on_remove` in
  `tests/gui/` now click its Add or Remove button, so a button that is no
  longer connected fails them (logged in `docs/ui/TEST_CHANGES.md`).
  `tests/test_gui_tests_use_controls.py` counts the direct handler calls
  left (160 of 186) and fails if the number goes up or down without the
  count in it following. **Why:** the audit's fix is incremental ("when
  a test is next touched"); the ratchet makes every later change to a
  test move the same way. The run-worker handlers (`_on_run_finished`
  and the like) are most of the rest: a test calls them with a result it
  built, where emitting the worker's signal needs a worker.
- **SR-10. One format for every length of time shown** (CQ-12, the part
  SR-4 left open; format chosen by Burki on 2026-12-14). The new
  `durations.duration_text` shows the largest unit and the next one
  down: "45 s", "2 min 5 s", "1 h 30 min", "3 d 4 h". A zero second
  part is left out ("2 h", "1 d"). Under 10 s the seconds keep tenths
  ("4.2 s"). The value is rounded to the smaller unit, halves up, so
  59.6 s reads "1 min" and never "60 s". Seven formatters now call it:
  the run's length in the top bar and messages, Run › History, the event
  timeline and Gantt bars, the mission sequence's step sentences,
  Mission output's report times, the explainer's Duration tile, and
  `scenario_checks.format_elapsed` (passes, late first pass,
  navigation build-up, sequence length). **Not changed:** time
  coordinates that need their decimals (the time cursor's "T+1.234 h",
  "At t = ..." in How was this computed?, Thermal's time label),
  diagnostic messages that name a limit in days, the CLI's report
  lines, Plan's contact-minutes column (a number under a unit header)
  and the SIL timing in µs and ms. **Golden outputs:** 32 files change,
  only the explainer's Duration tile and pass notes; no number moved
  (`scripts/update_golden_outputs.py` listed every difference before
  writing).

## Density stamped with its state's time (audit 2026-12 SIM-06 remainder, release check, 2026-12-15)

- **SIM6-1. The atmosphere density series is
  stamped one step earlier**, as the eclipse and panel series are
  (`service._state_times`). Burki chose "fix density now, then release"
  on 2026-12-15. **Why:** the atmosphere (priority 390, the geodetic
  proxy 395, the density scale 385) runs before the spacecraft (10), so
  at tick t it reads the state of t − step. Reproduced on template 28 on
  an eccentric orbit: at a 30 s step the density stamped t was 9.6 % off
  the density at t, and 0.35 % off the density at t − 30 s. The drag
  force is unchanged: it uses the density of the start of the step, as
  before.
- **The other three series of DA-4 stay as they are, because they do not
  lag.** The magnetic field, the magnetometers and the coarse sun sensors
  run after the spacecraft (priority −1), so they read the state of
  their own tick (the order that `spacemissionstudio pipeline` prints for
  templates 14, 22 and 47). The power sinks have no series of their own:
  their power reaches `battery_net_power`, which is restamped already,
  and a sink's value comes from modules that ran at the previous tick.
  **Not changed:** the coarse sun sensors and the thermal sensor read the
  eclipse factor of the previous tick, so their output differs only in
  the one step of a shadow entry or exit; a fix would reorder modules
  and change control results.

## Release guard: no prepared release left untagged (2026-12-15)

2.25.0 was prepared and merged on 2026-12-11 (#430). CI on the merge
commit first failed on an intermittent test crash, so the tag waited; the
re-run passed that afternoon, but the tag workflow was never started and
`develop` moved on. Nothing said so until 2026-12-15. The owner asked
that this cannot happen again.

- **GUARD-1. A scheduled workflow keeps one issue open while a prepared
  release is not finished.** "SpaceMissionStudio release guard"
  (`packaging/release_guard.py`) reads `develop`'s CHANGELOG, the tags
  and the GitHub releases every day at 07:17 UTC, after each push to
  `develop`, after a tag, after the tag and release workflows, and when
  a release is published. A dated section is a prepared release; it is
  finished when its tag exists and its release is published (the
  owner's rule of 2026-12-15: a release is done when it is published,
  not when it merges). **Why:** an issue assigned to the owner sends a
  notification and stays in the owner's list, and it closes itself, so
  it needs no one to remember it. A check in CI alone shows only on a
  page someone must open; a check that blocks merges would block the
  work after the release, not the missing tag.
- **GUARD-2. Overdue from the day after the heading's date: the run
  fails and the issue gets one comment a day.** The release check wants
  the tag on the heading's date, so a release not tagged by then has
  missed its day. The issue opens at once (a to-do from the merge on);
  the red run and the daily mention start the next day, so a release
  tagged on its day makes no noise beyond the issue. **Why:** 2.25.0
  would have been red on 2026-12-12, three days before anyone noticed.
- **GUARD-3. A release that will never be tagged is withdrawn in a
  file, with a reason.** `packaging/withdrawn_releases.txt`, one line
  `X.Y.Z  reason`. A line without a reason, or for a version without a
  dated section or with a tag, fails the guard (and its pull request).
  2.25.0 is listed: its changes ship in 2.26.0 (#448). **Why:** a
  release is never dropped in silence; skipping one is a reviewed
  change with its reason in the repository. The alternative, ignoring
  every section older than the newest tag, would have let 2.25.0 pass
  without a word once 2.26.0 was tagged.
- **GUARD-4. The guard never tags, builds or publishes, and blocks
  nothing.** Its token can write issues only (`contents: read`). It does
  not run in the release check or the tag workflow, so it cannot stop a
  tag, and it is not a required check. Tagging stays the tag workflow's
  job (releasing.md, section 6). A test checks the permissions and that
  no step tags, pushes or calls the release API to write.
- **GUARD-5. Every release that existed on 2026-12-15 passes.** All 35
  tags from 1.0.0 to 2.24.0 have a published release; 2.25.0 is the only
  dated section without a tag. So the guard starts quiet, and its first
  issue is the next real one.

## Spacecraft 3D models for every scenario (2026-12-15)

Burki asked that every template, example and new scenario shows a real
spacecraft, not a box, and that existing models are kept. 41 templates
(55 spacecraft) were drawn as a 1 m cube; 28, 32, 33, 34, 38 and 43 had
models of their own and keep them unchanged.

- **MDL-1. Stock models are built from the app's own shapes, in the
  scenario file.** `spacemissionstudio/model3d/stock.py` (`StockModel`)
  puts a bus, wings, antennas, sensors and thrusters together from boxes,
  panels, cylinders and cones; `scripts/_template_models.py` gives each
  template a model that matches what it describes (thrusters where it
  has thrusters, a dish for a comms link, a camera for imaging, flexible
  wings for 27). **Why:** shapes need no mesh files, so the models are our
  own work and redistributable (Q-02), stay small, and the model editor
  can change every part. The generator `_generate_templates.py` attaches
  them, and a test checks that it reproduces the template files.
- **MDL-2. The models drive the geometry: they apply their mass
  properties, and their facets where drag or SRP is on.** Burki chose
  "Models drive the geometry" on 2026-12-15 (the other option was a
  picture only, which left every result unchanged). The parts add up to
  the stated dry mass, with the remainder in the bus and a hidden block
  of internal equipment, which is sized and placed so that the centre of
  mass stays at the origin and the inertia stays as close to the stated
  one as the shape allows. Surface parts carry the template's drag
  coefficient and the optical properties of `engine/facets.py`.
  **Why:** a model that shows deployed arrays but leaves a cube's inertia
  and facets would contradict its own picture, and `model.stale` would
  warn on every template. **Exceptions:** orbit-only templates keep their
  typed drag area (an orbit-only scenario never applies facets);
  facets stay off where drag and SRP are both off (else the check
  "facets are unused" warns); template 44 keeps its cannonball SRP,
  because it disperses the SRP coefficient; template 41 keeps
  body-mounted cells instead of wings, because wings moved its pointing
  error past the 0.01 deg its description claims; template 23 keeps
  its equipment list as its mass budget (audit 2026-12 UX-18), so its
  model's parts carry no mass and the model types the spacecraft's mass
  properties (else the budget would count the dry mass twice; the mass
  budget then says "the 3D model's parts carry no mass: the budget is the
  equipment list"). The changed numbers are in `docs/changes.md`.
- **MDL-3. A new spacecraft starts with a model.** Add spacecraft, the
  constellation generator without a template, the four spacecraft
  presets and the examples (`build_a_scenario.py`, `hohmann_transfer.py`)
  start with a stock model and its mass properties applied (100 kg for a
  new spacecraft). Its facets start off: drag and SRP start off, and the
  user turns facets on in the model editor. **Why:** a new spacecraft is
  the first thing a user sees in the 3D view; a box there is what Burki
  asked to remove.

## SIL failure reports and debug mode (FSW review slices SW-03 and SW-07, 2026-12-15)

The December 2026 flight software review (FSW-UX-08, -13, -16) found
that a crash said "status -11" and nothing else, that the command line
wrote no report on failure, that "largest |residual| 0" was printed when
the program wrote nothing, and that a debugger could not be used: the
session ended 10 s after a breakpoint. Burki chose wave 1 of the review
on 2026-12-15, which includes these CLI changes. Decision IDs are
SW03-n and SW07-n, after the slice, so they do not clash with the FIL
decisions.

- **SW03-1. The report keeps its keys: a failed run's report has
  `"completed": false` and the reason as its first warning, `failed:
  <reason>`.** **Why:** no file-format change, so no schema step; a
  reader of the JSON (CI, jq) finds the reason without a new key. The
  step, the exit and the last inputs are in `SilRunError.failure`
  (`sil.runner.SilFailure`) for the CLI and the GUI, not in the file.
- **SW03-2. `sil --report` and `--residuals-csv` are written on
  failure too, marked "(partial: the run did not complete)"; the exit
  status stays 1.** A run that did not start (refused program, no
  socket) writes nothing and says so. **Why:** the review's proposed
  fix; CI keeps its artifact. The exit status is unchanged (ICD-02: 1
  for a failed input).
- **SW03-3. An exit status is named: POSIX signals by name and number
  ("segmentation fault (SIGSEGV, signal 11)"), Windows exception codes
  by name and hex ("access violation (0xC0000005)"), and status 128 + N
  as a shell's way to report signal N.** The signal numbers that Linux
  and macOS share are a fixed table, so the text does not depend on the
  machine that reads the number. A program killed by the simulation at
  the end gets no signal text: that signal is ours.
- **SW03-4. The program's whole output goes to a temporary file that is
  kept when the run fails (its path is printed) and deleted when the run
  succeeds; `SilOptions.log_path` keeps it at a chosen path.** No new
  CLI flag. **Why:** the report kept only the last 4000 characters; a
  flag beyond `--debug` and `--wrapper` was not part of the approved
  slice.
- **SW03-5. The inputs of the step that failed are printed on stderr, as
  the residuals are named, with units; three or more equal neighbours of
  one array are one row (`wheelSpeeds[3..35]  0`).** **Why:** the
  review's "last inputs"; a 36-slot wheel array is noise otherwise.
- **SW03-6. "no output written by the flight software" replaces
  "largest |residual| 0" when no signal was written at any answered
  step; "every step was dropped" when no step was answered in time; a
  failed run's first line says "did not complete".** The exit status
  without `--max-error` is unchanged: FSW-UX-13 names exit 5 there as a
  behaviour change for the owner.
- **SW07-1. Debug mode (`--debug`, `SilOptions.debug`) removes the
  handshake and step time limits and the deadline (`Timeouts.debug()`);
  `--deadline-ms` with debug mode is a usage error (exit 2).** **Why:**
  a step held at a breakpoint would count as dropped. A wait without a
  limit asks `should_cancel` every 0.25 s, so the GUI's Cancel still
  ends it. The report warns that the timing is not representative.
- **SW07-2. Without a wrapper, debug mode gives the process ID and an
  attach command for the platform; on Linux with
  `kernel.yama.ptrace_scope` above 0 it says `sudo gdb -p`. In a
  terminal, the CLI waits for Enter before the run.** **Why:** the
  program waits for its HELLO answer meanwhile, so the first step is
  not missed.
- **SW07-3. `--wrapper COMMAND` implies debug mode; the command (split
  as a shell would) gets this terminal, so its output is not kept; at
  the end the run waits for it to exit instead of killing it after
  5 s; the CLI ignores Ctrl+C for itself while it runs.** **Why:** an
  interactive debugger needs the terminal; gdb stays at its prompt after
  the program ends; Ctrl+C is the debugger's way to stop the program. A
  Python handler, not `SIG_IGN`, so the wrapper starts with the default
  action. A wrapper that is not found is refused before the run.
- **SW07-4. The exported `SIL_CONTRACT.md` is unchanged.** Debug mode
  lifts only the simulation side's limits; the program side has none
  during a session, and the export's files (and their golden copies)
  stay as they are.

## Thermal Solve uses the current thermal model (thermal review slice R1: TH-01, TH-08, 2026-12-15)

The December 2026 thermal review (TH-01, High, reproduced) found that
Run › Thermal's Solve solved the thermal model of the last run, not the
one in the editor: after a radiator edit a battery at 31.08 °C showed
22.47 °C, "Within limits". Burki approved thermal wave 1 on 2026-12-15,
which includes this change of public behaviour. Decision IDs are TS-n.

- **TS-1. Solve solves the editor's scenario when it differs from the
  run's scenario only in the content of thermal models; otherwise Solve
  is off with the reason ("Re-run first").** **Why:** the run does not
  read a thermal model, so the run's orbit, attitude, eclipses and 3D
  model are those of the editor; any other difference would mix a run
  with a scenario it was not made from.
- **TS-2. The test is a hash, `output_provenance.scenario_sha256_except_thermal`:
  the run provenance's canonical JSON with each spacecraft's `thermal`
  replaced by `true`.** Whether a spacecraft has a thermal model stays
  in, because a run records the Sun's and the central body's positions
  only then (`engine.series_names`). It is in `output_provenance.py`
  next to `scenario_sha256`, so both hash the same form. About 2 ms per
  edit for the largest template.
- **TS-3. A thermal model added or removed after the run, an editor that
  does not validate, and any other change each have their own off
  reason.**
- **TS-4. The page keeps a solve on screen after an edit and says in the
  status line that the editor's model changed after it, instead of
  clearing it.** **Why:** clearing on each keystroke loses the
  comparison the engineer is making; the line names the risk (TH-01's
  wrong reading) in words. The run-level stale banner still shows over
  the page after any edit.
- **TS-5. The record (`thermal.json`) gets the scenario that was solved
  (the editor's) and the run's provenance, as before.** No format
  change.
- **TS-6. A page that no editor feeds (a test, a script) solves the
  run's own scenario, as before.**
- **TS-7. The empty state's buttons are "Open the thermal model" (the
  spacecraft shown, else the first with a thermal model) and "Run";
  "Open the thermal model" uses the Scenario Editor's field navigation
  (R2a's `show_thermal_model`, after #461).** The hint texts now say
  "Spacecraft › Thermal model", the place that slice R2a gives the
  editor.

## SIL rebuilds, refusals and readable names (review FSW-UX, slices SW-01, SW-02, SW-05, 2026-12-15)

Burki chose "Wave 1 plus Software area" on 2026-12-15 (the flight
software and SIL review of December 2026). These are the
choices made in the three GUI slices. No file format, CLI or result
changes: the report, its JSON and CSV keep the raw signal names.

- **SWX-1. Run hashes the program again and asks in place.** On Run,
  `SilRunDialog.refusal` hashes the chosen program. A new hash after the
  tick shows "Rebuilt" with the file's modification time (UTC) and the
  new SHA-256, and clears the tick. **Why:** the consent (security
  analysis S-15) is for the bytes the user saw; asking again keeps it,
  and the user stays on the form. The runner keeps its own check just
  before launch, for a rebuild in the moment between Run and the start;
  its message ("start the run again") is now true, because the next Run
  asks in place.
- **SWX-2. The form watches the export folder, its `build` folder and
  the program** (`QFileSystemWatcher`, 250 ms debounce) and looks again
  when its page is shown. A program the user chose stays: only an empty
  field, or the old export's own build after a new export folder, is
  replaced. **Why:** the form is kept while the spacecraft list stays
  the same, so the program lookup ran only once (FSW-UX-03).
- **SWX-3. Refusals are worded without a page name** ("Not built yet:
  build the export in <folder>/build", "The program cannot be run: ...",
  "Tick ... to run it") and show in the comparison panel as
  "<spacecraft>: SIL run not started". A runner refusal that comes
  before any report shows there too. **Why:** the same text appears in
  a toast on Run › Run and in the panel on Flight Software.
- **SWX-4. "Not saved" is a line of its own on the card**, kept until
  any path to a clean state (`_mark_clean`: save, open, new, undo back to
  the saved state). **Why:** the 300 ms refresh rewrites the detail
  line; a separate line in the caution tone survives it.
- **SWX-5. The SIL panel names the program's origin** from the report's
  binary path: inside the spacecraft's recorded export folder gives
  "Built from the export in <folder> (exported <time>, <state>)",
  anything else "Not built from ...". **Why:** the path is all the
  report holds; a hash of the export's build would need a build record
  (FIL-05, later).
- **SWX-6. Readable names come from a table, then the payload header,
  else the raw name** (`sil/names.py`). The table holds the fields that
  the exported attitude flight software writes most, with their element
  kind (x/y/z, σ1..σ3, "wheel n") and plot unit; the header description
  is used only when the export's `manifest.json` gives the message type.
  **Why:** the header descriptions have typos and long sentences; an
  unknown field is not guessed at. Names that would read the same get
  their port in brackets. Kept out of `sil/report.py`, which slice SW-03
  changes in parallel.
- **SWX-7. A plot group "Flight software"** before "Other" in the
  Results catalog, for `<spacecraft>.sil_residual.<port>` series; its
  axis unit is the fields' shared unit, else "see Signals". **Why:** the
  residuals were in "Other" with the raw series name as title.

## 3D model editor: form fixes and undo (model editor review slices S1 and S2, 2026-12-15)

The December 2026 model editor review (`docs/reviews` copy in the
project files, findings ME-02, ME-03, ME-04, ME-07, ME-14) found that
the editor had no undo, deleted a part at once, had no shortcut, and
that its part form broke while the Equipment tab was open. Burki chose
wave 1 of the review on 2026-12-15. No file format and no result
changes. Decision IDs are ME-Sn.

- **ME-S1. One label column per area, not per window.** `finish_form`
  runs on each bottom tab and on every part form the editor builds,
  instead of once on the whole window. **Why:** `FormGrid` lined the
  part form up with the Equipment tab's much wider label column, so the
  part form's fields moved 168 px to the right (ME-03); and only the
  first part's form got its units in the fields (ME-04). The fix stays
  in `model_editor_dialog.py`; `gui/widgets.py` is unchanged.
- **ME-S2. The x/y/z (roll/pitch/yaw) captions go under the three boxes,
  and are the boxes' accessible names.** **Why:** beside the boxes they
  pushed the boxes below their least width on a 1280 x 720 screen
  (UI-28 test); under them the row keeps its width.
- **ME-S3. Undo keeps whole snapshots of the model and the devices'
  mounts (`gui/model_undo.py`), at most 200 steps.** **Why:** the
  model is a small dataclass (paths and numbers, no mesh data), so a
  deep copy per edit is cheap and no edit needs its own inverse. Edits
  with one key (one field, one tab) join one step while the focus stays,
  so typing "1.25" is one step. The selected part and the records of an
  IDM-CIC import made in the window go with each step.
- **ME-S4. Delete asks nothing; a toast says "Deleted bus. Undo:
  Ctrl+Z."** **Why:** the review's fix and the app's rule (modal
  dialogs only for destructive confirmations that cannot be undone);
  the same wording as Budgets' "Removed ... Undo: Ctrl+Z.". Toasts are
  not clickable in this app, so the toast names the key, and the parts
  panel has Undo and Redo buttons.
- **ME-S5. Shortcuts of the editor window: Ctrl+Z, Ctrl+Y and
  Ctrl+Shift+Z (and the platform's Redo keys), Delete in the parts list
  only, Ctrl+D Duplicate, Ctrl+N the Add menu.** **Why:** the review's
  list, minus F (fit the view): the view has no fit yet, slice S4 adds
  it with the view toolbar. A text field keeps Ctrl+Z for its own text
  while it has text to undo; otherwise the editor's Undo runs (a field
  took the key even with nothing to undo).
- **ME-S6. Duplicate and Delete are off without a selected part, and
  their tooltips say why; Add keeps its default masses.** **Why:** the
  review's "start new parts at 0 kg" would change what Add gives and an
  existing test's expectation (the hard rule: no weakened test); the
  axis labels clipped in the view are in `model_view_widget.py`, which
  slice S4 changes. Both stay open in the review.
- **ME-S7. The hook for picking in the 3D view (slice S4):
  `ModelEditorDialog.select_part(name)`, and a view with a
  `part_picked(str)` signal is connected to it at start.** **Why:** S4
  then needs no change in the dialog.

## 3D model view: picking, standard views and display options (model editor review slice S4: ME-05, ME-08, ME-14 axis labels, 2026-12-15)

The December 2026 model editor review found that the 3D view was a
preview only: a click selected nothing (ME-05), there were no standard
views, no fit, no projection switch and no wireframe, and a hidden part
that was selected showed nowhere (ME-08). The axis labels of a model
with no parts were cut ("_B", "y_", ME-14). Burki chose all of wave 1
(S1 to S4) on 2026-12-15. Only `gui/model_view_widget.py` changes; the
model editor selects a picked part through the hook that S1+S2 added
(`ModelEditorDialog.select_part`, connected to a view's `part_picked`).
Decision IDs are S4-n.

- **S4-1. The page reports a click and a turned camera through its
  title (JSON after a prefix, a `|` and a counter), as the Results
  plots do; no QWebChannel.** **Why:** the app has one way for a page to
  talk to Qt (`gui.plot_page`); a channel would add a second for two
  messages. Each part's mesh carries `meta = {"part": name}`, so a
  click on a cone, an axis or a normal picks nothing.
- **S4-2. Standard views are named by the body axis they look from
  (+X, −X, +Y, −Y, +Z, −Z) and Iso (+x, +y, +z, Plotly's starting
  direction); +Z and −Z keep +y up, the others +z. Keys 1 to 7 and F
  (Fit) work while the view has the focus.** **Why:** a spacecraft has
  no agreed front or top, an axis name is exact. A window-wide F or
  digit would take the keys from the forms.
- **S4-3. Fit keeps the direction the model is seen from and puts the
  camera at Plotly's starting distance, centred on the model.** The
  widget keeps the camera the user turned to (from `plotly_relayout`)
  and puts it in each figure; a new view, Fit or a projection change
  gives a new `uirevision`, so Plotly shows the camera asked for. **Why:**
  editing a part must still keep the camera, as before.
- **S4-4. Orthographic, Wireframe and Facet normals are in a Display
  menu, not three more buttons.** **Why:** the bar fits the view at the
  editor's smallest size (1280 x 720 screen, UI-28 test).
- **S4-5. The wireframe draws feature edges (where the surface ends or
  bends by more than 1°, vertices at the same place merged) over faces
  at 12 % opacity.** **Why:** triangle diagonals of flat faces are
  noise; the faint faces still take a click.
- **S4-6. Facet normals are arrows from each outer face's centroid
  (`DerivedModel.faces`, excluded faces left out), a quarter of the
  model's size long, in the secondary text colour, hover: face, area,
  normal.** **Why:** they show the plates drag and SRP act on, so a part
  turned the wrong way (ME-06) is seen; colour is kept for state.
- **S4-7. A hidden part that is selected is drawn as its dashed bounding
  box.** **Why:** simple and cheap for any mesh size; the part stays
  hidden.
- **S4-8. Axis labels: the scene reaches 1.3 times each axis tip and
  0.2 times below zero (an invisible trace).** Plotly cuts 3D text at
  the scene's box; with no part, each label sat on its edges.
- Left for later slices: part labels, section and clipping planes, a
  grid, a larger default share of the editor for the view and folding
  the bottom tabs (`model_editor_dialog.py`), move and rotate handles
  (S5).

## Records as one file per change (2026-12-15)

The owner asked for faster work. Almost every pair of parallel pull
requests conflicted on the same records: `CHANGELOG.md`,
`docs/DECISIONS.md`, `docs/ui/TEST_CHANGES.md`,
`compliance/docs/SUITP_test_cases.md` and `SDD_components.md`. Thus
every merge into `develop` made each open pull request merge `develop`,
regenerate and run CI (about 50 minutes) again.

- **Decision REC-1: records are new files in `changes/`, put together
  at the release** (`changes/changelog/`, `changes/decisions/`,
  `changes/test-changes/`; `packaging/records.py release`). Why: two
  pull requests that add different files never conflict, in a local
  merge and on GitHub alike, and the documents read as before once
  released.
- **Decision REC-2: not `.gitattributes` `merge=union`.** Why: GitHub's
  pull request merge does not apply merge drivers (GitHub community
  discussion 9288), so the pull requests would still show conflicts; and
  a union merge keeps both sides of an edited line without a warning.
- **Decision REC-3: names `<YYYY-MM-DD>-<topic>.md`, put in in the order
  of their names; CHANGELOG files use the headings Added, Changed,
  Fixed, Removed, Deprecated, Security, Documentation.** The four
  Unreleased entries moved into files; the Unreleased section keeps a
  note, and `tests/test_records.py` fails when an entry is written into
  it. Why: a fixed order without a merge tool, and the release still
  takes an entry written the old way, so none is lost.
- **Decision REC-4: the SUITP and SVS test-case lists and the SDD
  component table are regenerated at the release, not in each pull
  request.** CI still runs their generators and `check_drds.py` on the
  fresh output; the release check runs their new `--check`. Why: their
  totals and line counts change with nearly every pull request. The
  baseline that is tagged is the one that must be current, as for the
  PDF editions (PDF-22). The ICD files stay current in every pull
  request: they describe interfaces that a reviewer must see, and they
  seldom change.
- **Decision REC-5: the release check refuses a release while a record
  file waits in `changes/` or a refreshed listing is out of date.** Why:
  the release pull request cannot forget a record.
- **Decision REC-6: `HISTORY.md`, `docs/changes.md`, the user manual and
  the F12 ratchet files stay shared files.** Why: their changes are the
  content of the pull request, not a record of it, and they conflict
  seldom; a pull request merges `develop` when one does.

## SIL failure reports and debug mode in the app (FSW review slices SW-03 and SW-07, GUI part, 2026-12-15)

The engine and CLI part is in `docs/DECISIONS.md`, "SIL failure reports
and debug mode" (SW03-1 to SW03-6, SW07-1 to SW07-4).

- **SW03-7 (GUI part). The failure travels with the report in memory:
  `SilReport.failure` (a `SilFailure`, now in `sil.report`, with the
  message). `to_json` leaves it out and writes its message as the first
  warning**, so the CLI and **Save report...** write the same file, and
  the JSON keys stay as they were (SW03-1). **Why:** the run worker's
  `sil_report` signal and its slots keep their two arguments.
- **SW03-8. The comparison page shows a failed run's step as the first
  tile ("Stopped at step 31", t in s), its inputs on a **Last inputs**
  tab (a value sheet, equal array slots folded), and the path of the
  whole output above the program's output.** The tab is hidden for a run
  that did not fail, or that failed before the RESET.
- **SW07-5. In the app, Debug mode is a tick on the Run SIL form; it greys
  the deadline and the timeout and shows "Start through" (a command
  split as a shell would).** A wrapper that is not installed, or whose
  quotes do not close, is refused by Run with its reason. The process ID
  and the attach command stay on the progress strip for the whole run
  ("Debug mode: sat-1's flight software is process N, attach with gdb -p
  N"). **Why:** the app has no terminal for an interactive debugger, so
  the field's example starts one in its own window (`xterm -e gdb
  --args`); unlike the CLI, the app does not wait before the first step
  (a modal question from the run's thread would block it).

## Thermal and Software areas (thermal review R2, FSW review SW-10, 2026-12-15)

Burki chose "Wave 1 plus Software area" on the FSW review's card
(2026-12-15 12:48 UTC): one Software area on the rail, built with the
thermal review's R2 workspace in one design. This also answers the FSW
review's D2: decision FIL-6's "Reports › Firmware" is the Software area
now. No file format, no computed value and no command line changes.

- **WS-1. One workspace design: an area whose page is a side list of
  pages, the Scenario area's tree (`gui/workspace_area.Workspace`, a
  `PageTree`).** **Why:** the Scenario area already works this way, with
  its keys, problem counts and `MainWindow.show_view`; a second kind of
  side list would be one more thing to learn. A later page (Build,
  Tests, Report of FIL; Cases of R6) is one more `add_page`.
- **WS-2. Thermal and Software come after Exports on the rail, with
  Ctrl+8 and Ctrl+9.** **Why:** Ctrl+1 to Ctrl+7 keep their areas, so no
  shortcut that users know changes. Their commands' area ids are
  `thermal` and `software` (`gui.actions.AREAS`).
- **WS-3. Thermal › Analysis is the same thermal page as Run › Thermal
  and Results › Thermal: a third place of its `SharedTab`. The page's
  tabs are the list's sections there, and its own tab bar is hidden
  while the area holds it.** **Why:** one page, one set of results and
  workers (TF-3). Run › Thermal and Results › Thermal stay, because the
  manual and users find the page there. `SharedTab.moved` and the
  breakout's `changed` show the tab bar again when the page is in
  another place or its own window.
- **WS-4. The thermal model is edited where it was, in Scenario ›
  Spacecraft › name › Thermal model; Thermal › Thermal model lists each
  spacecraft's model and opens it there (Edit Thermal Model, or a
  double-click).** **Why:** the model is an input of the scenario, and
  its form belongs to the spacecraft's form, which the scenario editor
  builds again on Undo, a list change or a mode change. Moving the live
  form to another area would leave it stale after such a rebuild. The
  table gives the overview R2 asked for (state, nodes, conductors with
  heat pipes, radiative links, heaters, cases; the three presets when
  the model names no case), and in Orbit only mode says that thermal
  needs Full attitude.
- **WS-5. Software › Projects is the Flight Software page as it was,
  without the comparison; Software › SIL runs holds the comparison and a
  list of this session's SIL runs (finished time in UTC, spacecraft,
  outcome, steps, dropped steps). Picking a row shows its comparison
  again. A run that did not start is a row too ("Not started").**
  **Why:** the review puts SIL results with the runs, not under the
  exports (FSW-UX-06). The list is for this session only, as the run
  history's failed runs are: the app keeps no SIL report on disk unless
  the user saves it, and a stored list would be a new file. The SIL
  options stay on Run › Run (one Run, U-18); **Prepare a SIL Run** goes
  there in SIL mode. Exports keeps its rows for the flight software
  project and the SIL report, which now name and open these pages.
- **WS-6. Two Lucide icons are added from the pinned `lucide-static`
  1.52.0 package (checksum as recorded): `thermometer` (Thermal) and
  `cpu` (Software).** **Why:** the bundled set had no icon for either
  subject. Same package, same licence, so no new dependency.
- **WS-7. The rail's least height is its buttons' own height
  (`NavRail.minimumSizeHint`), so the rail scroll area (VC-01) scrolls
  instead of cutting the buttons.** **Why:** a rail button's least
  height is the style's 32 px control height, under its 37 px icon
  height. With eleven buttons at 1280 x 720 and the Problems panel open
  (464 px of room for 498 px), the layout cut each button to 35 px. Now
  the rail scrolls by 34 px there; the window's least height does not
  change, because the scroll area's least height is still 120 px.

## Thermal easy to find (thermal review slices R2a and R3: TH-02, TH-03, TH-11, 2026-12-15)

Burki approved wave 1 of the thermal review on its decision card
(2026-12-15 12:59 UTC). No file format and no computed temperature
changes.

- **TF-1. The thermal model is a section of the spacecraft of its own,
  "Thermal model", after "3D model" (`spacecraft_editor.TAB_TITLES`), so
  the tree has a node for it under each spacecraft.** **Why:** the tree's
  nodes are the editor's sections; a node that showed a group inside
  another section would scroll to it and still be "3D model". The group
  itself, its fields and its paths (`thermal...`) are unchanged.
- **TF-2. In orbit-only mode the section stays in the tree and says
  "Thermal needs the attitude", with "Switch to Full attitude"; the
  group stays off and hidden as before.** **Why:** the cases are solved
  on the run's attitude. The switch sets the scenario's mode (one edit,
  undone by Undo) after the click, because the new mode rebuilds the
  form that holds the button. The spacecraft editor as a dialog shows
  the reason without the button (no scenario to switch). An assumed
  attitude for orbit-only thermal (the review's later option) is not
  built.
- **TF-3. Results › Thermal is the same page as Run › Thermal, not a
  copy: the one `ThermalWidget` moves to the tab picked
  (`gui/shared_tab.py`); the other tab holds an empty stand-in.**
  **Why:** a second page would solve and hold results twice. A move is
  about 5 ms (268 widgets). While the page is in its own window, its
  placeholder moves instead. The module keeps the page's places in one
  registration, so the Thermal workspace (review slice R2) can take it.
- **TF-4. Palette: "Thermal › Edit Thermal Model of <name>" per
  spacecraft, "Thermal › Solve Thermal Model" (shows the page and
  presses Solve when it is on) and "Thermal › Thermal Results"; the
  palette ranks entries whose category starts with the first word after
  those whose name does.** **Why:** "thermal" listed six templates before
  any way to the editor (TH-02). The order of every other query whose
  matches have no such category is unchanged.
- **TF-5. Template 20 is named "20 - Sensor and wheel-motor
  temperatures", and its description points to templates 33 and 34;
  the file name stays.** **Why:** it has thermal sensors and a wheel
  motor, no thermal model (TH-11). File names are identifiers
  (`scenarios/catalog.py`). Its scenario hash and its golden file's
  headline change (`docs/changes.md`). Template 33's description names
  the new place of the heaters (its hash changes, no output does).
- **TF-6. The thermal editor's spacecraft carries the flexible solar
  arrays (`SpacecraftEditorDialog._thermal_target`).** **Why:** an array
  node's capacitance comes from the array (thread R4's follow-up); a
  cell that does not read gives no arrays rather than an error there.

## The thermal editor shows what the solver uses (thermal review slice R4: TH-06, TH-07, 2026-12-15)

The December 2026 thermal review (`reviews/thermal-2026-12.md`) found that
the thermal model editor hid the values the solver uses (C, mass and cp
blank on generated nodes; a conductance only on a button; face optics only
as a coating name, TH-06), and that structured data was typed as text
(ranges "low, high", cp(T), k(T) and case overrides as JSON, a conductor
table of 12 columns, TH-07). Burki chose wave 1 of the review on
2026-12-15 (R1, R2a+R3, R4). This slice is R4. No file format and no
computed temperature changes: the editor writes the same JSON.

- **TE-1. Computed columns are read-only columns of the same tables
  ("C used [J/K]", "G used [W/K]", "α used", "ε used"), grey, with the
  source on hover; a value that cannot be computed shows "—" and why.**
  **Why:** the review's proposed fix; beside the inputs, the engineer sees
  input and result on one row. A column kind "c" that `records()` skips
  keeps the round trip exact.
- **TE-2. The values come from `thermal.network`: `build` now calls two
  new functions, `node_capacitance` and `facet_optics`, which the editor
  calls too.** **Why:** one code path, so the editor cannot drift from
  the solver. The move is exact (same operations, same order); the golden
  files and the thermal V&V tests are unchanged.
- **TE-3. A cp(T) node shows C at 20 °C and a k(T) conductor shows G at
  the table's first temperature, as `network.build` reports them; the
  hover says that the solve reads the table at the node temperatures.**
  **Why:** no temperature is known before a solve.
- **TE-4. The columns are computed 150 ms after the last edit and when
  the group shows, on the GUI thread; the model's thermal geometry is
  cached (four models).** **Why:** about 10 ms for template 32 after the
  first build (27 ms), below the 50 ms rule; a worker is not needed.
- **TE-5. A conductor's kind-specific inputs move from the table to a
  form under it, which shows the selected conductor's kind only; the
  table keeps name, nodes, kind and G used.** The columns stay in the
  table model, hidden, so the record and the tests reach them as before.
  The **Conductance** button and its label are gone: G used shows the same
  value and how for every row. **Why:** the review's "form per conductor
  kind"; 12 columns, most of them empty, made the wrong column easy to
  fill.
- **TE-6. A range cell is edited with two number fields (lowest,
  highest) and, for an optional range, a box for none. A highest below
  the lowest is marked out of range, never changed (HF-04).** **Why:**
  the review's range picker; a swapped range was a likely error.
- **TE-7. cp(T), k(T) and a case's overrides are edited under their
  table, not in a dialog** (CLAUDE.md: modal dialogs only for destructive
  confirmations and wizards). Each valid change is written to the cell at
  once; until the editor's content is valid it says what is wrong and the
  cell keeps its last valid value. A JSON cell no longer opens a line of
  JSON: a double-click or F2 opens its editor. **Why:** no OK button to
  forget, and no invalid JSON in the model.
- **TE-8. The case editor lists the parameters a case can change (the
  environment, then each record's fields by kind; a conductor's of its
  kind) by the Studies picker's labels, with "Other parameter, by its
  path"; a value is read by the field's type, and `thermal.cases.apply`
  checks the set.** **Why:** the review's parameter picker; a misspelt
  path or a wrong type is refused at its row, not as a validation error
  at Solve. The JSON page still takes any override.
- **TE-9. Not in this slice:** picking faces in the 3D view (the model
  editor review's S4 builds the picker; thermal reuses it later); the
  form's view of the spacecraft has no flexible solar arrays, so an array
  node's C shows "—" in the editor until R2a passes the arrays (the solve
  is not affected).

## Typed units in number fields (model editor review ME-01, slice S3, 2026-12-15)

Burki chose all of wave 1 of the model editor review (card 2026-12-15
13:41 UTC), including S3, knowing that it changes every number field of
the app.

- **UT-1 The field's suffix is its unit.** A field reads the unit it
  shows (`units.suffix`: " m", "°", " kg·m²") as its own; a typed unit is
  converted to it (`units.convert_typed`). Why: every form already puts
  its unit in the suffix (M4a, `units_into_fields`), so no form changes.
  A field without a suffix takes a number only, and says so.
- **UT-2 The value is shown in the field's unit after the edit.** `12 mm`
  becomes "0.012 m". Why: HF-14, one display unit per quantity; the file
  keeps its unit. The optional mm display for the editor (review S3) is
  left out: it is a setting and the editor is S1+S2's file.
- **UT-3 Exact factors.** Factors are fractions and pi is kept apart, so
  `3 ft` is 0.9144 (not 0.9144000000000001) and `10 RPM` is 60 °/s. Why:
  the field shows the shortest exact text of the value it holds.
- **UT-4 A unit the field cannot take is held, never dropped.** The box
  shows the text, keeps the value from before the edit and is marked as
  an error (the HF-03 and HF-04 mechanism), so Problems lists it and Run
  stays off. The message names the quantities and the units the field
  takes. While the text can still become a unit (`3 f` before `3 ft`) the
  mark waits for the end of the edit.
- **UT-5 Units are matched by quantity** (length, mass, time, angle,
  temperature, current, data), so compound units convert (`g*cm^2` to
  kg·m², `mN*m` to N·m). Temperatures with their own zero (°C, °F)
  convert only as a unit alone. A name of two letters or more is read in
  another letter case when that case names one unit only (`MM`, `KG`);
  one letter is not (`k` is not K, `t` is not T).
- **UT-6 Whole-number fields** take a converted value only when it is a
  whole number (`1.5 min` is 90000 ms; `0.5 ms` is refused, not rounded).
- **UT-7 What a held text with its own unit shows:** the box hides its
  suffix while it shows "12 kg", so it does not read "12 kg m";
  `suffix()` still gives the field's unit, and the suffix comes back when
  the text is corrected or a value is set.
- **Not changed:** files, results, `value()` of every field for numbers
  typed without a unit, `6,928` refused (HF-04).

## Visual comfort and layout (audit 2026-12 VC-01 to VC-14, 2026-12-15)

The visual comfort audit (`docs/audit/visual-comfort-2026-12.md` on the
audit branch, 14 findings). Burki approved the three decisions on
2026-12-15 ("All three as recommended"): VC-06, VC-07 and VC-09.

- **VC-1. The main window fits the screen at UI scale 150 % and 200 %
  (VC-01).** Every area page sits in a scroll area (`shell.PageScroll`)
  whose minimum is `PAGE_SCROLL_MIN` (320 x 120 px), the navigation rail
  scrolls (`shell.RailScroll`), and the window's minimum stays within
  `WINDOW_MIN_SIZE` (560 x 384 px) whatever area, tab or panel is open.
  Settings › Appearance names the largest UI scale at which the window
  fits this screen (`largest_fitting_ui_scale`: 150 % on 1280 x 720 and
  1366 x 768, 200 % on 1920 x 1080). **Why:** at 150 % on a 1280 x 720
  screen the window was 1054 px wide (the 3D View's toolbar) and 923 px
  (the Timeline), its status bar and right edge off the screen. A page
  that needs more room now scrolls inside the window.
- **VC-2. Dialogs fit the screen at every UI scale and cut off no text
  (VC-02, VC-03, VC-04).** A dialog's body is a `ScrollBody`; the fit
  filter keeps a shown dialog on the screen when its content grows; side
  by side forms of a `FormGrid` align their label columns separately (the
  phasing dialog was 860 px wide); the Walker pattern and solar activity
  choices are shorter, with the detail in a tooltip; the startup fetch
  dialog's text is no longer held to 420 px. `tests/gui/layout_checks.py`
  finds cut-off text (a label, button, check box or drop-down narrower
  than its text) and overlapping siblings; every dialog is checked at
  1280 x 720 at 100 % and 150 % and at 1920 x 1080 at 200 %.
- **VC-3. Error and warning toasts stay at least 10 s, wait while the
  mouse is over them and leave a trace (VC-05).** Each is logged
  (`spacemissionstudio.gui`, ERROR or WARNING) and shown in the status
  bar, once (a toast from `report()` is already logged). **Why:** a
  6 s toast that vanished under the mouse left no record of what failed.
- **VC-4. An error the user is still typing shows at the field only
  (VC-06, Burki's decision).** The field's own message shows at once;
  the banner and the Problems counts follow once the user leaves the
  field, pauses typing for `SETTLE_MS` (1 s), or the form is flushed. The
  Problems panel no longer opens by itself: its count in the status bar
  shows the change (rule G8 changed; `tests/gui/test_panels.py`). In the
  embedded editors the banner sits below the form, so the field being
  typed into does not move.
- **VC-5. A third theme, Dim (VC-07, Burki's decision).** Canvas
  `#1B1E23`, surface `#212429`, raised `#272B31`, hover `#2D3239`,
  borders `#353B44` and `#434A55`, text `#CDD1D7` (10.2:1 on the
  surface, 10.9:1 on the canvas), secondary `#A7AEB8`, muted `#9AA1AC`,
  accent `#6FA0F7`, text on the accent the canvas. Its shares are the
  dark theme's except the control border and disabled text (0.51) and
  the shadow (0.40). One status word changes, `status.critical.text`
  `#FF817A` (the brief's red was 3.6:1 on a selected row). Its plot
  colours are its own (VC-6). Light and Dark keep their look; System
  still follows the platform's light or dark setting, so Dim is chosen
  by hand (View › Theme › Dim, Settings › Appearance). **Why:** in the
  dark theme 93 % of the screen is near black and body text is 16:1,
  which makes text bleed for many readers with astigmatism; the light
  theme is 93 % near white. Dim is for long sessions in a dim room.
  `BRIEF["dim"]` is this app's own, not part of the shared brief.
- **VC-6. Every dark plot colour is 4.5:1 on the surface (VC-09,
  Burki's decision).** The dark palette is now `#7766FF #9CA30D #B66776
  #36A9A3 #DE28BA #CC8FED #7E75B8 #C742D0` (was `#5B4AEA #929D03
  #9D4B46 #15A8AE #BE1099 #B76CE9 #72579D #C642D0`); the dim palette
  `#787BFF #9DA303 #C67181 #3BA99E #F333C3 #D797FC #8584C2 #D255DC`, also
  4.5:1 on its surface. Same order and hue families. **Why:** slot 1
  (every single-series plot) was 3.18:1, slots 3, 5 and 7 3.1 to 3.3:1.
  Raising only those four broke the colour-vision floors (indigo and
  magenta moved onto violet, brick onto olive under deuteranopia), so
  the search (OKLCH, every slot free within 12 degrees of its hue) kept
  all the existing rules: CIEDE2000 floors on the first six slots
  (measured dark, dim: normal 19.1, 18.6; protan 10.7, 10.3; deutan 10.7,
  10.4; tritan 9.1, 9.2), OKLab 15 between neighbours, 9 from every
  status colour and the accent (a closer one at least 15 degrees of hue
  away), OKLCH chroma 0.09 or more, and as little change as possible.
  The 3D View and the live map take the new dark steps (5.1:1 or more on
  black). The light palette is unchanged.
- **VC-7. Hovered and selected rows and disabled text are checked
  (VC-10).** `CONTRAST_PAIRS` gains the status icons (3:1) and words
  (4.5:1) on `bg.hover` and `bg.selected`, `text.link` on `bg.selected`,
  and `text.disabled` at 3:1 on the canvas, surfaces and hover fill.
  Light changes, each moved in OKLab lightness steps of 0.005 until it
  passed: `status.critical` `#F94749` (was `#FF4D4F`), `status.serious`
  `#DB690E`, `status.caution` `#B57E03` (2.86:1 on a hovered row),
  `status.normal` `#069E5B`, `status.standby` `#2E90CF`;
  `status.critical.text` `#D9053F` (hue moved 5 degrees so it stays 15
  OKLab from the brick plot colour), `status.serious.text` `#B64B02`,
  `status.caution.text` `#956102`, `status.normal.text` `#037D3D`,
  `status.standby.text` `#0572AC`; `text.link` `#2461E9` (4.49:1 on a
  selected row). `DISABLED_SHARE` is now per theme, the control border's
  share (light 0.51, 2.41:1 before; dark 0.42, 2.73:1 on hover before).
  **Not changed:** the light canvas against the surface (1.07:1) and
  `border.subtle` (1.2:1). They are area edges, not text or controls,
  and changing them would change the light theme's look.
- **VC-8. A compact empty state is as tall as its lines at its current
  width (VC-08).** Its size hint follows its width (`EmptyState.sizeHint`)
  and is renewed when the width changes. **Why:** its vertical policy is
  Maximum, so it kept the height of its lines at their preferred width,
  and in the 277 px Trace panel its last line was cut off.
- **VC-9. Unticked attitude gains show four significant figures
  (VC-11),** as the legend beside them does. **Why:** the field showed
  `0.07388888888888889` and cut off its unit. An unticked gain is not
  written to the file, so the engine still applies the exact value; a
  gain the user ticks is the value shown.
- **VC-10. Shorter versions before a cut, and room where there is room
  (VC-12).** The top bar leaves out the source, then the save state's
  word (its icon still shows it), before it cuts the run state
  (`ElidedLabel.set_variants`); the whole text stays its tooltip. The
  run phase in the status bar may take 480 px (was 320) while the bar has
  room. Home's category and text filters go under the "Templates" title
  in a narrow column, and one under the other in a narrower one. The
  Walker and solar activity choices are shorter (VC-2). **Not changed:**
  the order of the top bar's text (save state, run, source), which tests
  and HF-17 rely on.
- **VC-11. Budgets › Equipment: the lower tables are tabs, a shared
  source is said once (VC-13).** The power modes, system modes and power
  settings are tabs below the equipment list, each at the full width.
  When every item (two or more) has the same mass source, a note above
  the list says it and the Mass source column is hidden; **Edit Sources**
  shows the column until another spacecraft is shown. **Why:** at
  1280 x 720 the page had four scroll regions, one scrolled sideways and
  one cut a row, and template 23 repeated its source in all 14 rows. The
  side-by-side widths of UI audit B12 (`fit_lower`) went with the
  splitter.
- **VC-12. Reduce motion follows the system until the user sets it, and
  stills busy bars (VC-14).** Unset, it reads the system's setting once
  (`theme.system_reduces_motion`): Windows "Show animations in Windows"
  (`SPI_GETCLIENTAREAANIMATION`), GNOME's `enable-animations`
  (gsettings) and macOS "Reduce motion" (`defaults`), each with a 2 s
  limit; anything else is "animations on". With it on, a progress bar
  that does not know how long a task takes is hidden while it would
  only move (the run's, until the run reports a fraction, and the
  reference data fetch's); the words beside it say what runs. GUI tests
  pin the system setting to "animations on" (`tests/gui/conftest.py`),
  since a Windows runner may have animations off.
- **VC-13. In a window narrower than 1455 px the Inspector opens at
  `theme.INSPECTOR_SHARE` (22 %) of its width.** Before VC-01 the area
  stack was as wide as its largest page, hidden or not, which squeezed
  the Inspector to about 277 px at 1280 px; every layout beside it was
  made and tested at that width. With the pages scrolling (VC-01) it
  opened at its full 320 px, and on Windows' fonts the Attitude control
  page, the sensor and actuator forms and Budgets › Power's tables
  scrolled sideways. **Why 22 %:** 282 px at 1280 px keeps the room those
  pages had, and from 1455 px it is `INSPECTOR_WIDTH` as UI-56 chose. A
  width the user drags it to, or a saved layout's, is kept; Reset Layout
  fits it again.
- **VC-14. Rows that keep to their room.** A vector's Normalize goes
  under its x, y and z boxes when the line has no room, so the row is no
  wider than its boxes and unit; the template wizard's hint goes under its
  field where beside it would take more than two lines (an 800 px screen
  gave it 64 px, seven lines, once the dialog stayed on the screen); the
  pointing parameters' legend and the space-weather sheet's note wrap; the
  project import report cuts a long folder in its middle (whole in its
  tooltip). Two event filters (main window, Home) read their widgets with
  `getattr`: a window that Python's garbage collector frees has its
  attributes cleared while Qt still deletes its children, whose last
  events still reach the filter.
- **VC-15. The 3D view bar wraps.** The model view's bar (standard
  views, Fit, Display) is a flow layout that goes onto a second line in a
  narrow view. On one line its 476 px held the model editor 1156 px wide
  at UI scale 150 %, against 853 px of room on 1280 x 720 (the
  dialogs-fit test, once the S4 picking bar merged). Its least width is
  now the widest button.

## The Visual Studio lookup says why it found nothing (CI watch, 2026-12-15)

On 2026-12-15 the test
`test_msvc_is_found_through_vswhere_and_passes_the_probe` failed once on
GitHub's `windows-2025-vs2026` runner (CI run 49648864439, job
152917139786) with "vswhere.exe found no Visual Studio with the C++ x64
tools", and passed on the same image in five other jobs that hour. The
lookup returned `None` on six different paths without saying which, so
the log could not tell why. The five passing jobs measured the lookup at
5.45, 5.67, 6.80, 6.89 and **55.41 s**; the time limit of each step was
60 s. The failing job's test session took as long as the 55 s one's
(about 24 min), and this change's own CI run measured 41.32 s. A
timeout is thus the likely cause, not a proven one; the next failure
names its cause itself.

- **MSVC-1. `fil.compilers.visual_studio_lookup()` returns a
  `VisualStudioLookup`: the candidate or `None`, an outcome word
  (`found`, `not-windows`, `no-installer`, `no-c++-tools`,
  `vswhere-failed`, `vswhere-timeout`, `no-vcvars64.bat`,
  `vcvars64.bat-failed`, `vcvars64.bat-timeout`, `no-cl.exe`), a reason,
  and per program run its exit code (or that it was stopped), its time
  and the last 600 characters of its output.** `describe()` puts them on
  a few lines; the Windows test uses it as its failure message and
  writes it into the test report (`msvc_lookup`).
  `_visual_studio_candidate()` stays as the candidate of the lookup.
  **Why:** a CI failure must explain itself without a re-run.
- **MSVC-2. `vcvars64.bat`'s own output is no longer thrown away:
  `cmd.exe` runs `"vcvars64.bat" 2>&1 && echo SMS-VCVARS64-ENVIRONMENT&&
  set`, and the lines before the mark are the batch file's output, the
  lines after it its environment.** The step now runs through
  `fil.compilers._run` (which takes a whole command line as a string on
  Windows), so at the time limit the batch file and every program it
  started are stopped (`taskkill /T`), not only `cmd.exe`. **Why:** the
  batch file's `[ERROR:...]` lines say why it failed; one pipe and one
  mark need no temporary file.
- **MSVC-3. The time limit of `vswhere.exe` and of `vcvars64.bat`
  (`VISUAL_STUDIO_TIMEOUT_S`) is 180 s instead of 60 s, and Cancel
  stops the Visual Studio step (`candidates(cancelled=...)`, passed on
  by `find_compilers`).** This replaces the sentence of decision FIL-19
  that the Visual Studio step is not stopped. **Why:** 55 s was measured
  on a passing runner; a limit three times the slowest measurement
  leaves room for a busy machine. A longer limit is only acceptable when
  Cancel and a closing window need not wait for it (FIL-19).
- **MSVC-4. An installed Visual Studio whose C++ compiler cannot be set
  up (every outcome but found, not-windows, no-installer and
  no-c++-tools) adds a note to the search: "Visual Studio's C++
  compiler could not be set up: <reason>".** Settings › Firmware shows
  the notes after the summary. **Why:** before, such a Visual Studio was
  left out of the list without a word. No Visual Studio, or one without
  the C++ tools, is a normal machine and gets no note.

## Detailed templates, wave 1 (2026-12-16)

Burki (2026-12-16): "it would be great if all templates and examples would
be detailed, where it makes sense of course." The review
(`/mnt/project-files/reviews/templates-detail-2026-12.md` in the project
files, findings TD-01 to TD-10) sorts the templates into starters,
showcases and lessons. Burki chose on its decision card "Enrich in place,
in waves": the starters and showcases get the detail, the lessons that
teach one effect stay as they are, and the touched templates' results
change. Wave 1 is 07, 19, 22, 23, 26, the presets and the examples.

- **Decision TD-W1-1: the flight detail is one set, from the device
  catalog.** `engine.spacecraft_templates.add_flight_detail` gives a
  spacecraft the ASTRO APS star tracker (8 arcsec), the ARIETIS-NS gyro
  (1.5e-6 rad/s), an SS200 sun sensor on each face (110 deg, noise
  0.004), the MM200 magnetometer, four wheels in a pyramid (each axis
  35.26 deg above the XY plane, so each wheel reaches every body axis
  alike and any three still control all three axes) and navigation errors
  derived from those sensors: attitude step 8 arcsec bounded at 3 sigma,
  rate step 1.5e-6 rad/s bounded at 3 sigma, Sun heading bounded at
  0.9 deg (3 x the SS200's 0.3 deg), position and velocity those of
  template 41 (a GNSS receiver's 10 m and 0.1 m/s). Only datasheet
  values: the wheels get no friction, because the VRW-D-6 datasheet gives
  none. The presets apply it by default; `build(detailed=False)` gives the
  bus as before, which templates 27, 33, 34, 35 and 36 keep until their
  wave (their files and results do not change).
- **Decision TD-W1-2: degree-80 gravity where solar pressure is on.**
  Explain flagged 20 templates: "gravity degree 10 leaves out ~3e-05
  m/s^2, more than SRP ... degree 76 matches it". Wave 1 sets 80 in 07,
  22, 23 and 26. Measured cost on 4 CPUs: template 22 (one day, orbit
  only) 3.2 s as before; 23 5.4 s against 4.3 s; 26 +45 %. 19 has no SRP
  and keeps degree 10.
- **Decision TD-W1-3: 26 keeps Berlin as its only station.** A Svalbard
  station would downlink all the data, and the memory that overflows
  between Berlin's pass groups is the template's lesson. Svalbard stays
  in its "Try changing".
- **Decision TD-W1-4: albedo on where the sun sensors are detailed** (07,
  23, 26). The SS200 on -X reads up to a quarter of a full reading from
  Earth's reflected light alone (23). The sensors do not drive the
  control (the flight software reads the navigation message), so albedo
  changes the sensor outputs only.
- **Decision TD-W1-5: the bus loads follow template 23's equipment list.**
  07 and 19 (body-mounted cells, no payload) carry 35 W, the list's
  platform load without payload and radio, and a 150 Wh battery: 07 uses
  about 20 Wh in each 35 min eclipse, a 14 % depth of discharge. 20 keeps
  its 0 W bus: its subject is its temperatures, and its wave is with the
  thermal templates.

Basilisk's `mtbMomentumManagement` prints "no convergence in 30 svdcmp
iterations" once in a run of 23 now, as template 33 already did four
times before this change: its SVD of the field-rod matrix gets an
ill-conditioned field at one step. The dipole commands stay finite.

**Decision TD-W1-6: the regression baseline of 07, 23 and 26 checks
their attitude value by value only on Linux.** The baseline is recorded
on Linux. Windows draws other navigation errors from the same seed
(`std::normal_distribution` is left to the standard library). With the
datasheet errors, a Sun heading within 0.9 deg, those draws moved the
attitude, wheels and power of 07, 23 and 26 by up to 0.30, 1.64 and
3.5e-3 of scale on Windows CI. No tolerance up to the 1 % cap covers
that. On another library these templates' attitude-driven outputs now
follow the sensor rule: only their counts are compared. Their orbit and
pass geometry is still compared value by value, and Linux CI still
checks every value at 1e-6. A second, Windows baseline was not recorded:
the baseline is one file per template, and the Windows numbers would be
another random draw, not a reference. Template 23's wheel speeds also
moved by 2.6e-6 of scale between Linux CI and a development machine.
Its rods' momentum management solves an ill-conditioned system, as 33's
does, so it gets 33's 1e-5 for its wheel speeds.

## Detailed templates, wave 2 (2026-12-16)

Wave 2 of Burki's "Enrich in place, in waves" (template detail review,
`/mnt/project-files/reviews/templates-detail-2026-12.md`). It covers the
showcases 04, 26, 27, 28, 32, 35, 36, 38, 41 and 43. Every low-orbit
showcase with solar pressure now uses degree-80 gravity (TD-W1-2). 03 at
GEO keeps degree 10, where the field beyond it is negligible.

- **Decision TD-W2-1: 41 flies the presets' flight detail.** Its
  illustrative errors (0.02 deg, 0.001 deg/s) become those of the
  datasheet sensors: 8 arcsec and 1.5e-6 rad/s, bounded at 3 sigma. Six
  sun sensors give a Sun vector, and four wheels sit in a pyramid. The
  pointing stays within what the errors imply: about 0.015 deg against
  0.07 deg before. 41 has no solar pressure and keeps degree 10.
- **Decision TD-W2-2: 27 flies the true attitude.** It takes the presets'
  sensors and four wheels but no navigation errors. The sun sensors'
  errors move the pointing by about a degree, which would bury the
  wings' 0.001 deg ringing, the template's lesson.
- **Decision TD-W2-3: 26's equipment list is 23's platform with the
  camera and a mass memory.** Its items are marked `mass_in_model`: the
  3D model's parts already hold the 150 kg, so the list adds no second
  mass. Of 23's 49.5 kg payload allocation, 6 kg is the camera, 0.5 kg
  the memory, and 43 kg stays an allocation.
- **Decision TD-W2-4: 35 and 36 fly 26's detailed spacecraft.** They get
  its sensors, wheels and navigation errors, but not its equipment list:
  their camera draws 25 W, not 26's 15 W. Their plans keep every number
  their descriptions give.

Not in this wave: 03's propellant budget and equipment list, and the
sensor mounts of 28, 32 and 43. Mounts change no result (only the design
checks read them), and 03 needs the generator to reproduce it first.

## Detailed templates, wave 3 (2026-12-16)

Wave 3 of Burki's "Enrich in place, in waves" (template detail review,
`/mnt/project-files/reviews/templates-detail-2026-12.md`, finding
TD-06). It gives the starter 23 and the imagers 26, 35 and 36 a thermal
model, after template 48 showed the detailed one.

- **Decision TD-W3-1: one platform thermal model for 23 and 26.** It is
  made by `_platform_thermal` in `scripts/_generate_templates.py`, so the
  two cannot drift apart. The bus is under MLI. A radiator node takes
  whole bus faces (-x on 23, +y and -y on 26): the radiator panel is not
  in the surface model. Each such face gets the panel's area share of
  OSR optics and MLI for the rest. The avionics (the bus load) reach the
  radiator through an 8 W/K heat pipe.

  The battery dissipates 3 W and sits on 0.15 W/K isolators, so it stays
  warm by itself. Its two heaters (12/15 and 10/12 degC) are only a
  backup and stay off in every case.
- **Decision TD-W3-2: 35 and 36 inherit 26's model.** They fly
  `build_26()`. Their camera draws 25 W, not 15, and runs about 10 K
  warmer (15 to 19 degC against 5 to 9 degC).
  `build_26(detailed=False)`, which template 48 flies, has no thermal
  section and does not change.
- **Decision TD-W3-3: a steered template's thermal numbers get 1 % or
  0.05 K on another standard library.** Those
  templates (TD-W1-6) fly attitudes that move with the library's draws.
  The temperatures follow them, and 1 % of a temperature near 0 degC
  would be millikelvin. Texts still match exactly.
- **Decision TD-W3-4: a body's ephemeris is not a spacecraft.** A thermal
  model records the Sun's and the Earth's positions. The run summary
  counted those as a second spacecraft and put the spacecraft's name in
  every card label of templates 32, 33, 34 and 48. It now leaves out
  every series named `ephemeris.*`.

## A detailed thermal example, template 48 (2026-12-16)

Burki asked on 2026-12-16 for a thermal example with more nodes, better
fidelity and accuracy, and chose "Richer model, today's solver" on the
decision card: a new template of about 40 nodes, with no change to the
thermal solver or the file format, and no change to the results of the
other templates. The model is built by `scripts/_template_detailed_thermal.py`,
called by `scripts/_generate_templates.py` (`build_48_eo_detailed_thermal`).

- **DT-1. Template 48 is template 26's Earth-observation microsatellite
  (550 km, Sun-synchronous, nadir pointing) with its own 3D model and a
  39-node thermal model.** Each unit inside the bus is a part of the
  model (not visible, not in the surface model) and a node of its own;
  the six bus panels are nodes without parts, so their faces carry the
  sunlight. **Why:** a detailed thermal model is built on the 3D model
  the run flies, as template 33's is, so the run's orientation and
  eclipses drive it.
- **DT-2. The conductors come from sourced coefficients:** a filled
  (`library.FILLED_JOINT_W_M2_K`) or bare (`BARE_JOINT_W_M2_K`) bolted
  joint over each unit's mounting area, the panels' edges and the
  focal plane's copper strap as material conductors, the battery on
  isolators (0.2 W/K) and the mirrors and tank on flexures and tabs.
  Aluminium 6061-T6 uses NIST's fits (trc.nist.gov/cryogenics): its
  specific heat as a table, its conductivity as a constant (151.3 W/m/K
  at 0 degC). **Why:** a table of conductivity per conductor made each
  step rebuild the conductance matrix and the Solve took over 10 minutes;
  from 0 to 30 degC the fit rises by under 3 % (151.3 to 155.7 W/m/K).
- **DT-3. The radiation inside the bus is a grey-body estimate:** each
  unit exchanges with the panels it does not sit on in proportion to
  their areas (effective emissivity of the unit's and the panels'
  0.88), and the panels with each other by area; exchanges under
  0.012 m^2 are dropped and the rest scaled to keep the total. **Why:**
  the thermal model computes no view factors inside the bus; the
  builder's docstring calls it an estimate, and a ray-traced exchange is
  the thermal review's slice R8.
- **DT-4. Two thermostatic heaters only (the battery strings, on at
  3 degC, off at 6 degC); the mirror, focal plane, tank, lines and
  thruster valve heaters are constant dissipations ("control heaters").**
  **Why:** with nine thermostats next to tightly coupled nodes, the heaters
  cycled, the orbit-periodic start did not converge in 100 orbits, the
  half-step check was about 3 K and the heater sizing took over 15
  minutes. Real heaters of this kind are proportional controllers that
  hold a near-constant mean power, which a constant dissipation stands
  for.
- **DT-5. The radiators are flush panels on their faces (`_flush_panel`),
  not the stock radiator that stands 2 mm off.** **Why:** standing off,
  the radiator's inner face was exposed to space, which doubled its
  radiating area.
- **DT-6. End of life is a case of its own, made with case overrides:**
  the radiators' white paint becomes its UV-aged entry
  (`white_paint_a276_uv_1036esh`), the MLI's outer layer
  `kapton_al_siox_1mil_uv_2400esh`. **Why:** the begin- and end-of-life
  hot cases side by side show what ageing does (about 8 K on every unit).
- **DT-7. Template 48 flies template 26's spacecraft without the flight
  detail of templates wave 1 (`build_26_earth_observation_data_downlink(detailed=False)`,
  as 35 and 36 do): degree-10 gravity, no albedo, three wheels and no
  navigation errors.** **Why:** built on the detailed 26, template 48's
  attitude, wheel speeds and torque-rod dipoles on Windows were about
  1e-4 of their scale off the Linux baseline (largest 0.216, 1736 numbers
  beyond 1e-6; the same on a re-run), while template 26 itself matched bit
  for bit. On Linux the same run is not sensitive: a change of 1e-10 in
  the inertia or 1e-12 in the orbit moves its outputs by the same order,
  and the same CI shard passes. The cause was not found. Without the
  flight detail, 48 matched on Windows bit for bit (CI on f6d3036 and
  a37b7bd). The thermal results are the same with and without it (to
  0.1 K, checked on Linux), and the attitude is only the thermal model's
  input here. A later wave that details 48 must find the cause first.

## Home screen review (2026-12-16)

Burki asked for a review of Home against seven UX rules (primary tasks first, quick start, new and expert users, calm layout, system status, empty condition, errors to prevent), with the table approved before any change ("Approve all of it", 2026-12-16). The review is in the project files (`reviews/home-screen-2026-12.md`).

| ID | Decision | Rationale |
|---|---|---|
| HOME-1 | Home's Start column leads with one card: **Continue** (the file opened or saved last, `recent_files.last()`) or, with no listed file, **Start here** (template 22, the README's first step, and one instruction). New blank scenario and Open follow as secondary buttons. | The most frequent start is the last work; a new user needs one first step, not an empty list. |
| HOME-2 | The start card's button is Home's one accent while no scenario is open (Restore while recovered work waits); Open template is always secondary. | One primary action (rule 4); UI-03 keeps Run as the accent once a scenario is open. |
| HOME-3 | A recent entry opens with one click (the double-click's second release within 0.6 s is ignored); a click on its pin pins it. Pinned files come first, never drop off, and survive Clear; Delete removes them too. The pins, the last file and the Home choices are kept in `settings.ini`, like the list. | Rule 2 (one click), rule 1 (pin); no scenario or project file format changes. |
| HOME-4 | The start-up reference-data card asks only when a file needs attention (`reference_data.needs_attention`) or the files could not be read, once they are read in their worker. | Rule 5: show only what can stop the work. This replaces the earlier "ask at every start" requirement; Burki approved the change with the table. |
| HOME-5 | After a crash, the recovery offer is a card on Home, not a modal box. The recovered scenario is read at start and kept in memory; this session's own autosave may write the recovery file meanwhile, and Discard then deletes the file only while it is still the crash's. | Rule 7 (no box to close before work); keeping the copy in memory means new work is still autosaved while the card waits. |
| HOME-6 | Settings › Layout gains **At start** (Show Home, the default, or Open the last scenario again) and **Home › Learn**. Learn holds the manual, How SpaceMissionStudio computes, the shortcuts and the palette, folded. | Rule 3: skip Home, hide the help area. |
| HOME-7 | Keys: Continue `Ctrl+Shift+O` (free in the registry) and `Enter` on Home (the start button has the focus when Home shows); `Alt+1` to `Alt+9` and `Ctrl+F` on Home only (shortcuts of the Home page). | Rule 3: a shortcut for every primary action. |
| HOME-8 | What a recent scenario is ("Orbit only · 2 spacecraft · Earth · 550 km circular ...", the template cards' own words) is read with `load_scenario`, one file per turn of the event loop, cached by file and modification time. | Design rule 6: no read of up to ten files at once on the GUI thread. |
| HOME-9 | An area's page is made inside the area stack, and its content goes in last (`shell.AreaPage`, `Shell.register`), so the content is reparented once instead of four times. The window shows in 2.5 s instead of 3.0 s (develop e47e549, offscreen Linux, 4 CPUs; `MainWindow()` 2.0 s instead of 2.5 s). The review's target, Home shown in under 1.5 s by building the other areas after the first paint, is **not met**: it needs every area's content made lazily, a larger change left for a later slice. | Rule 2: show Home quickly. The measured value is written down because the target is not met. |

## Test children end from outside (2026-12-16)

The CI watch found `develop` red on Windows at `e47e549` (run
49775130863), and the same test failed on PR #470 (run 49777652313):
`test_style_sheet_swap` printed its result, then its child hung in its
own `TerminateProcess` call or crashed at it. F12-13 had added that
call to skip Qt WebEngine's crashing exit teardown.

- **F12-21. A test child that built a `MainWindow` is stopped by the
  test, not by itself.** It prints a marker when its check has passed
  and waits on its standard input. The test reads its output
  (`tests/marker_child.run_until_marker`) and stops it on the marker
  (`Popen.kill`, which is `TerminateProcess` from another process on
  Windows). The child's exit code after the marker is not checked; an
  exit or a hang before the marker fails the test with the exit code
  and standard error. If the test's process is gone, the child's
  standard input closes and it leaves with `os._exit`. **Why:** the
  exit is not what such a test checks, and on Windows even
  `TerminateProcess` on the own process hung or crashed after the
  check had passed. This replaces F12-13 for test children. The
  release workflow's installed-GUI smoke step keeps its own
  `TerminateProcess`; it is not a pytest test.

## Release guard without Issues (2026-12-16)

The release guard (GUARD-1 to GUARD-5) failed on `develop` on
2026-12-16, in runs 49728498107 and 49747178121, after 2.27.0 was
merged. The repository is a fork with Issues turned off, and GitHub
answers HTTP 410 to every write under `/issues`. The run went red on
that, not on the release, and the owner had no issue either. The owner
chose to change the guard rather than turn Issues on.

- **GUARD-6. The guard reports in its run; the issue is an extra where
  Issues are on.** A step reads `has_issues` from the repository. The
  issue step runs only when it is `true`, with `continue-on-error`. If
  a write fails anyway, the result step warns, and the result is still
  the guard's. Where Issues are off, the summary says there is no issue.
- **GUARD-7. The red run is the loud part, and it comes from the
  release.** As in GUARD-2, the run has a warning annotation on the
  heading's date. From the next day it fails with an error that names
  the release, and GitHub mails the failed run. **Why:** a
  repository setting must not turn a clean `develop` red, or hide a
  missing tag. Failing while a release is still on its day would turn
  each release merge red for the minutes before its tag.

## UXP-8 Command names in sentence case (2026-12)

The owner took the UX/UI review's recommendation: one case style for
every action, and one name for each action.

- **What changes:** the label of every command that does something
  (59 of 103), the buttons with the same action ("Edit sources", "Find
  compilers", "Prepare a SIL run", "Remove operations section", "Edit
  thermal model"), the own-window texts ("Open <view> in own window",
  "Bring back", "Show window") and every place the manual, the guides,
  the reference pages, `docs/DESIGN.md` and `docs/ui/UI_OVERHAUL_PLAN.md`
  name them. Mnemonics keep their letter; IDs, shortcuts, order and
  categories do not change.
- **What keeps its capitals:** names of places and documents, because
  they are the titles on the screen the command opens (Design Checks,
  End of Life, 3D Model..., Reference Data..., Change History..., User
  Manual, How SpaceMissionStudio Computes), menu and submenu names (Own
  Windows, Time Cursor), and proper names (Monte Carlo, Walker, CCSDS,
  OEM, ROE, SIL, PDF).
- **Not changed:** the records of past releases (CHANGELOG, HISTORY,
  DECISIONS, the audits) say what the names were then; a template's
  description text (template 44 names "Open Monte Carlo Results...")
  stays, as template files are kept byte-identical; it reads the same
  apart from case.
- **One name for one action:** Results › Thermal's empty page said "Open
  the thermal model" for what the Thermal area calls "Edit thermal
  model"; both say "Edit thermal model" now.

## No widget is deleted while Qt restyles the application (SRelD K-44, 2026-12-16)

The CI watch found a crashed Windows test worker on PR #474 (job
153691360173): an access violation in `apply_theme`, at the new sheet of
`set_app_style_sheet`. The dump's native stack is `QPalette::operator=`
on a null palette under `QStyleSheetStyle::polish` (by its place among
the unexported frames) under `QApplication::setStyle`. `setStyle`
restyles from a copy of the list of all widgets made before it starts;
a widget deleted during the walk stays in the copy and is read later.
A Linux script that deletes a widget at that point crashes the same way
(`QWidget::style()`, SIGSEGV). Python code runs during the walk (the
app's style polishes each widget; event filters see style and palette
changes), and Python can delete a widget there. A probe on the whole
Linux GUI suite saw no widget destroyed during a restyle, so what
deleted the widget on Windows is not known.

- **K44-13. `theme.widgets_kept_alive(app)` wraps every app-wide
  change of a theme switch** (`setStyle`, `setFont`, `setPalette` and
  both `setStyleSheet` calls of `set_app_style_sheet`). It deletes the
  widgets waiting in `deleteLater` first, but only when no event loop
  runs on the thread (start-up, scripts, tests; Qt WebEngine does the
  same for its own widgets); it holds the automatic garbage collection
  until the end and gives it back as it was; and each change holds a
  Python reference to every widget there is when it starts, so a
  widget that Python owns and drops meanwhile is deleted after that
  change. **Why:** these are the ways Python can delete a widget while
  Qt walks its copy; a running event loop is left alone, because a
  delete there could reach an object whose code is still on the stack.
  It costs nothing measurable (a switch of the main window, about 4200
  widgets: 530 to 800 ms before and after, offscreen, Linux). The
  application already collects garbage on its GUI thread only
  (`background_threads`), so the collector path was open mainly for
  scripts and tests; the dropped-window path was open everywhere.
- **The stress test runs in a child process** with the main window and
  the automatic collection on (`tests/gui/test_theme_switch_stress.py`):
  on each style change a widget's content is replaced and the old
  content dropped (a reference cycle and a window whose last reference
  goes), for 12 switches. Before K44-13 the child crashed (SIGSEGV,
  every run, Linux); with it no widget is destroyed during Qt's
  restyle.

## UX/UI review: the owner's decisions (2026-12)

The owner took the five recommendations of the UX/UI review (2026-12-16,
"yes as per your recommendations").

- **UXP-4 Six type sizes stay.** The brief asks for two or three; each of
  the six sizes (11 caption, 12 small and table, 13 body, 15 section, 18
  page, 22 display) has one role, and tests pin them.
- **UXP-5 One Export... menu on Results › Plots.** Export CSV..., Save
  PNG..., Save SVG... and the Export all submenu (PNG or SVG with CSV,
  Reproduction bundle..., CCSDS ephemeris (OEM)...) are the entries of
  one button's menu, as Run › Thermal's Save... (UI-44). The entries keep
  their names, so the manual's words still find them; the paths now read
  "Results › Plots › Export... › ...". The attributes `export_button`,
  `save_png_button` and `save_svg_button` are the menu's actions, and
  `export_all_button` is the submenu's action, which turns the submenu on
  and off as a whole.
- **UXP-6 A sequential colour scale for temperatures.** Plasma (Plotly's
  "Plasma", matplotlib's plasma) replaces the reversed RdBu: absolute
  temperatures have no natural middle, and a diverging scale's white
  centre read as one. Plasma is perceptually uniform, rises in lightness
  with temperature and holds no grey, so the grey of a part in no node
  stays distinct. Display only: no result or exported file changes.
- **UXP-7 The Inspector stays as it is** when it shows no field: the
  user opens it on purpose.
- **UXP-8 Command names in sentence case** come in a separate pull
  request (menus, the shortcut table and the manual change together).

## UX/UI review and polish (2026-12)

The owner asked for a review of the whole interface against a list of
principles (order and restraint, one grid, one accent, WCAG AA, one icon
style, units beside values, short motion, visible state, consistent
names), with the fixes in order of visible impact and no change of
function. 138 screenshots of the light theme at 1440 x 900 (the screen
harness) were the base.

- **UXP-1 Spacing only from the tokens.** 47 layout calls in 12 modules
  set a bare pixel gap, 18 of them off the 4 px grid (2, 6, 10, 14 and
  26 px). Each now takes `theme.SPACE` or the new
  `theme.FORM_SPACING` (`label` 12 px, `row` 8 px, the values Settings
  and the link budget window already used). Off-grid values go to the
  nearest step that keeps the old look: 6 to 8 between rows and inside
  banners, 10 to 12 between sections and 8 inside a list, 14 to 12, 2 to
  4. The top bar's vertical margin goes from 6 to 4 px, so the bar stays
  compact. The vector row of a parameter form is indented by its check
  box's indicator and gap (style metrics), not by 26 px. Rationale: one
  change in `typography.py` now moves every page, and
  `tests/gui/test_design_rules.py` keeps it so.
- **UXP-2 Result cards align their content to the top.** A card is as
  tall as its row; its content was centred, so a one-line label started
  lower than a two-line one beside it. The value and its unit share a
  baseline (they were bottom-aligned, so the smaller unit dropped like a
  subscript).
- **UXP-3 16 px icons in the Mission Sequence list** (it drew 18 px),
  from `ICON_SIZE["ui"]`.
- **Not changed, for the owner to decide:** the six type sizes of the
  design rules (the brief asks for two or three); Title Case command names
  beside sentence-case buttons; the four export buttons on Results ›
  Plots; the Inspector shown empty on pages without fields; the diverging
  RdBu scale for absolute temperatures. The pull request lists each with a
  recommendation.

## Visual sweep of the whole GUI (audit 2026-12 VS-01 to VS-17, 2026-12-16)

Burki asked on 2026-12-15 for screenshots of every window, dialog, popup, menu and tooltip. Then for a search for glitches and fixes for all of them (Linux only). The report is `docs/audit/visual-sweep-2026-12.md` (17 findings). Every fix keeps the values, the files and the results as they were.

- **VS-1. The 3D View's control bar wraps (VS-01).** `mission_view_widget._TwoGroupBar` holds the playback group and the view group; when the bar is narrower than both on one row, the view group goes under the playback group. Its least width is the wider group's (601 px, was 1054 px). **Why:** a `QTabWidget` is as wide as its widest page's minimum. So one wide bar made every page of the **Results** area scroll sideways with the Inspector open, at 1280 x 720 and 1440 x 900.
- **VS-2. A number cell shows 12 significant digits and keeps the exact value (VS-02).** The facet table's cells show `format(value, ".12g")` and keep the exact text as item data; an unedited cell saves that. **Why:** the full repr showed floating-point noise; rounding the saved value would have changed what an open-and-OK writes (the earlier 6-digit loss).
- **VS-3. A row of rates converted from rad/s goes under its label (VS-03).** The initial attitude group wraps all its rows; the three rate fields may be as wide as a single number. **Why:** a field keeps every digit of the converted value, about 150 px of text.
- **VS-4. Long plain tooltips wrap (VS-04).** `theme.style.AppStyle.polish` hands Qt's tooltip label to `theme.tooltips.prepare`. It shows a plain text over 80 characters as escaped rich text, which Qt wraps like any rich-text tooltip. Only that label is watched; **why:** Qt wraps only rich text; 105 of 930 tooltips were one line 900-1440 px wide. An application-wide Python event filter was tried first and crashed the test run (events of objects being destroyed).
- **VS-5. An empty choice says why and is off (VS-05, VS-06).** The thermal pages' Spacecraft choice: "No run yet" or "No thermal model"; the 3D View's camera choice: "Camera". With a placeholder Qt selects no entry by itself, so the code selects the first.
- **VS-6. A stack of pages as tall as the page shown (VS-16).** `widgets.CurrentPageStack` shows one page and hides the others, so the layout leaves them out. **Why:** a `QStackedWidget` asks every page for its height for a width (a form with wrapping rows), whatever its size policy. So the ROE dialog kept room for six rows under the four safe-formation rows.
- **VS-7. Smaller layout fixes (VS-07 to VS-15, VS-17).** The scroll area corner is transparent; the SIL runs comparison is hidden until the first run; the compilers table's empty state has no button of its own; a stretch under the device card; content-sized Budgets columns get `SPACE["md"]`, and hidden ones are measured too; swatch padding `SPACE["sm"]`; the run mode actions hide their icons in the menu (`setIconVisibleInMenu(False)`, the palette keeps them); the simulation mode choice is as wide as its longest entry; path fields at least `FIELD_WIDTH["choice"] * 3 / 2` (480 px) wide and showing their start; the 3D page hides its own scroll bars. VS-17 was not confirmed (no WebGL offscreen); the rule is harmless.

## Build in the app: the FIL build pipeline and the export's Build button (FIL-04, FIL-05, SW-06, 2026-12-17)

| ID | Decision | Rationale |
|---|---|---|
| FB-1 | FIL-04 and FIL-05 come forward to serve the export (FSW review section 6, item 2; the owner asked for the review's follow-ups on 2026-12-16). Their scope is the design's section 11 minus the generate step, which belongs to the firmware projects (FIL-08) | The export already holds its generated files; the pipeline is the same code a firmware project will use |
| FB-2 | The export builds with C99 plus the compiler's extensions (`-std=gnu99`), the "minimal" warning profile, `_USE_MATH_DEFINES` on MSVC, and `m` or `ws2_32`, as its `CMakeLists.txt` does. `fil.flags` gained the `gnu99/gnu11/gnu17` standards for this; MSVC takes the plain standard | The Basilisk modules use `M_PI`; the strict "embedded" profile would bury the user in warnings on vendored code that the review does not ask to change |
| FB-3 | `fsw_adapter_host` is built from every `.c` file under `adapter/`, not from the two files that `CMakeLists.txt` lists | The adapter guide tells users to add their sources; picking them up spares an edit of a CMake file the app does not read. Other libraries still need CMake (manual) |
| FB-4 | App builds go to `~/.spacemissionstudio/fil/exports/<hash of the export path>/builds/<key>/`, never into the export; `latest.json` names the newest successful one; 5 builds kept | Design section 11.2 (the app's data folder); the export's files and its `manifest.json` hashes stay untouched, so a build never makes an export "Changed on disk" |
| FB-5 | The SIL form's default program is the newest (by file time) of the app build's `fsw_host`, taken from `build.json` with its SHA-256 checked, and a CMake build in `<export>/build`. A form that shows the export's build follows a newer build when its page is shown again | "The program found by the build record and not by a path guess" (FSW-UX-02); both ways of building stay valid |
| FB-6 | The trust tick stays for app-built programs | Removing it is FIL-08's job, with the process guard of FIL-07; S-15 applies until then |
| FB-7 | The build key covers the snapshot's hashes, the targets, the options, the interface version and the compiler's command, name, version text, target, size and modification time; a failed build is recorded but never reused | Design section 11.4; a failed build must be built again after the user's fix even if the key matched |
| FB-8 | A finding in `generated/`, `basilisk/` or `host/` of an export is marked "a bug of SpaceMissionStudio" | Design section 11.3: those files are the app's; Basilisk's sources are vendored unchanged by the app |
| FB-9 | Refused flags also include `-iquote`, `-idirafter`, `-imacros`, `-include`, `-isysroot`, `-fprofile-use`, `-o` and MSVC `/Fe` `/Fo` | Each reads a file outside the snapshot or redirects the build's own outputs; same reasoning as the design's list |
| FB-10 | Ctrl+B on the Projects page builds the card that has the focus, else the only buildable card; a page-local shortcut, not an app command | The review asks for Ctrl+B on the export card; a global command would need a target when several spacecraft are exported |
| FB-11 | A build folder is named by the first 16 digits of its key, the export's folder by 16 digits of its path's hash, and an object file by its source's file name and 10 digits of a hash of its path and defines; `build.json` keeps the whole key and reuse checks it | MSVC's `cl.exe` cannot open a path over 260 characters: with the whole 64-digit key and the folders in the object names, the CI's Windows build failed (about 310 characters) |

## A late result of the run-list worker is ignored (2026-12-17)

The CI watch found a Windows failure on `develop` (`3f08998`, job
154068838823) in
`gui/test_own_windows.py::test_the_input_differences_are_a_window_of_their_own`,
the same AttributeError as at the 2.27.0 release. PR #468 had made the
test wait for the earlier runs (`RunHistory.wait_loaded`) before it sets
a stand-in run.

The cause was in `wait_loaded`. It disconnects the worker's `done` signal, waits for the worker and lists the runs. The
worker can send `done` before that disconnect. Qt then queues the call,
and a disconnect does not take back a queued call. A PySide6 6.11
script showed it: 200 of 200 queued calls arrived after the
disconnect.

The event loop then listed every earlier run again and sent `loaded`
again, into the stand-in run.

- **RH-1:** `RunHistory._on_loaded` does nothing when no worker waits
  (`wait_loaded` has listed the runs). Rationale: the smallest change
  that makes `wait_loaded` do what it says; a test-only change would
  leave earlier runs listed twice in the app.
- **RH-2:** the new test `gui/test_run_history_loading.py` makes the
  order of events itself: the worker ends, its call waits in the queue,
  then the wait starts. So it fails every time without the fix, on every
  platform. A repeated stress test would only make the failure likely.

## Meshed thermal models and the banded temperature map (TM-01 to TM-09, 2026-12-17)

The owner asked why the thermal results do not look like a
finite-element thermal tool's (a meshed spacecraft, one colour per
element, a banded legend) and said the lumped model is not enough, and
that Generate from the 3D model must mesh too. The owner picked "Mesh
templates 33, 34 and 48" on the thread's decision card (2026-12-17
08:43Z): those three templates change results, every other template
keeps its numbers byte for byte.

- **TM-01 A node may carry a `mesh`; elements are not stored.**
  `mesh` holds `element_size_m`, and optionally `thickness_m` and
  `conductivity_w_m_k`; a node without it is lumped as before. The
  elements are cut again from the 3D model at every solve. Section
  version 5, written only when a node has a mesh (TW-01's rule).
  Rationale: a stored mesh goes stale with every model edit; three
  numbers per node keep the file small and diffable.
- **TM-02 Elements are thin shells.** Capacity shared by part mass,
  then by area; conduction `k t L / d` between elements sharing an edge,
  `d` fold-corrected across a box's edge; `t` given or mass over density
  and area; `k` given, the material's, or aluminium 6061-T6's 167 W/(m K)
  (ASM Handbook via MatWeb). Rationale: spacecraft walls are thin; a
  through-thickness gradient needs solid elements, which the 3D model's
  surface parts do not have.
- **TM-03 A meshed network is solved sparsely; a lumped one as before.**
  Links as lists, Jacobi-preconditioned conjugate gradients (numpy only),
  radiative links by their secant conductance (symmetric). The periodic
  start judges a meshed network by its named nodes' capacity-weighted
  means. Rationale: a dense solve of a few thousand nodes is too slow and
  too large; keeping the dense path for lumped networks keeps their last
  digits; element-level judging made a thermostat-held unit's neighbours
  drift at the unit's pace and template 33's safe mode miss its 50 orbits.
- **TM-04 What the user typed lands on elements.** A contact on the
  touching element pairs by overlap area; other conductors, heat pipes
  and radiative links on the nearest elements of each end; dissipation
  and heaters by area; a thermostat reads the node's mean; limits against
  the coldest and hottest element. Two nodes that share a part (a box's
  panels by face entries) are joined only by the typed conductors.
  Rationale: the model the user built keeps its meaning, and a panel
  model with typed edge joints does not get its joints twice.
- **TM-05 Results stay per named node.** Mean, coldest and hottest
  element, exact flows between named nodes; the element temperatures go
  to the 3D map and to `thermal_<case>_elements.csv` and
  `thermal_<case>_element_temperature.csv`. Rationale: every table,
  finding, margin and record keeps its shape.
- **TM-06 Generate meshes.** First built as a default with a Lumped
  choice; replaced by TM-09 the same day.
- **TM-07 Templates 33, 34 and 48 are meshed.** 33 and 34: bus (two
  0.5 mm face sheets), arrays and radiator at 0.1 m; 48: the six panels
  (two 0.4 mm face sheets), two radiators and two array panels at 0.2 m;
  the units stay lumped. Ray-traced exchange refuses a meshed model.
  Rationale: the card's choice; the units are boxes whose gradients
  nobody reads, and meshing them would only slow the solve.
- **TM-08 The banded temperature map.** Run › Thermal › 3D model draws
  each element (each face of a lumped node) in the flat colour of its
  band: a discrete legend, `<` and `>` bands with a fixed range, element
  edges, a caption with the case and time, Plasma (default, UXP-6) or
  Rainbow, Export picture…. Rationale: the picture the owner showed;
  Plasma stays the app's colour-blind-safe default.
- **TM-09 Generate always meshes, finely.** The owner, 2026-12-17
  12:02Z: the generator "shall also create very detailed models and
  never just" lumped ones. The editor's Lumped choice and
  `thermal --generate --lumped` are removed; `api.thermal_model` meshes
  by default and refuses `element_size_m=None`. The suggested element
  size aims at about 4000 elements (was 1500): 5 cm on template 33's
  microsatellite, about 2300 network nodes, a case in about 27 s (10 cm:
  578 nodes, 8 s; the bus's hottest element 26.4 degC at 5 cm against
  21.9 degC at 10 cm). A node can still be made lumped by clearing its
  Element [m] in the editor; the template builders keep the engine's
  lumped call, so no template changes. Rationale: the owner's words.

## 3D model editor: groups of parts (2026-12-17)

Model editor review 2026-12, slice S12 (finding ME-11). New `model3d/groups.py` and `gui/model_groups_tab.py`; `model3d.model.placements` composes every part's pose.

| ID | Decision | Rationale |
|---|---|---|
| GR-1 | Groups are additive optional fields (`model.groups[]` with `name`, `position_b_m`, `rotation_deg`, `parent`; `parts[].group`), written only when set. No schema version step and no migration. | Burki's card asked for a schema step with a migration; the migration rules (`schema/migrations.py`) say additive fields with a default need none, as for D-01. Files without groups stay byte-identical and still open in 2.28; a file with groups is refused there with "unexpected field", never read wrongly. |
| GR-2 | A part's position and rotation are in its group's frame; a group's in its parent's frame (the body frame for none). Body pose = group chain composed outermost first. | The usual CAD assembly rule; moving a group moves its contents without rewriting them. |
| GR-3 | A part in no group takes exactly the old path (`rotation_matrix(rot)`, `position`), so every derived result is bit-identical for models without groups. | Checked over all 126 template derives (old and new code, fresh and cached). Golden files unchanged. |
| GR-4 | Putting a part in a group, taking it out, making, nesting and taking apart a group keep every part where it is in the body frame (values rounded to 10 significant digits, as the editor writes). | Grouping is organisation, not a move; a moved part would be a surprise. |
| GR-5 | A stowed pose of a part in a group is in the group's frame and is reframed with the part. | One rule for both configurations. |
| GR-6 | Moving the model's origin moves the parts in no group and the outer groups only. | The groups inside move with their parents; moving them too would move their parts twice. |
| GR-7 | Mirror copy of a group: the copy's frame is `M F L` (body reflection, group frame, the group's own y reflection) and everything inside is mirrored about its frame's own x-z plane, as `placement.mirrored` mirrors one part. Names swap `+plane` and `-plane`. | The exact mirror image with proper rotations only, nested groups included. |
| GR-8 | The placement helpers (turn, place against, point an axis, mirror) work on the body pose and write back in the group's frame. | The buttons mean the same for every part. |
| GR-9 | The parts list keeps model order (a row is a part's index); groups show as "in <group>" on the row and as a tree in the Groups tab. The filter hides rows, it does not reorder them. | Every editor action addresses parts by row; a tree in the list would change all of them. |
| GR-10 | Bulk edit is a **Selected parts** menu (an icon button beside the filter) with the flags, the material and the group; each choice is one undo step. Delete and Duplicate still act on the current part. | The editor's minimum height must stay within 416 px at 150 % (dialog fit test); a header button adds no row. |
| GR-11 | Known limit: an IDM-CIC re-import's origin shift and the launcher envelope read body-frame values through `placements`; the IDM import itself writes parts in no group. | IDM-CIC has its own assembly tree; mapping it to groups is a later slice. |

## 3D model editor: measure, mass report and header strip (2026-12-17)

Model editor review 2026-12, wave 2 slices S6, S7 and S9 (findings ME-06's unchecked overlaps, ME-09, ME-12, ME-13). Burki asked for the review's remaining slices on 2026-12-16 ("I also want your optional follow-ups").

| ID | Decision | Rationale |
|---|---|---|
| MR-1 | The distance between two parts is exact for triangle meshes: every vertex against every triangle both ways, and every edge against every edge (`model3d/measure.py`, numpy only). Above 20 million element pairs it is measured between the vertices only and says "Approximate". | Exact for the shapes and normal CAD exports without a new dependency (no scipy); a 389k-triangle mesh against a box stays exact. |
| MR-2 | Overlap = an edge of one part strictly crosses a face of the other, or points just inside one part (each triangle's centroid moved 1e-4 of the part's size against its normal) lie inside the other. Touching faces never count. | Vertex tests alone miss two same-section boxes pushed into each other, the error ME-06 describes. |
| MR-3 | A part fully inside another is reported only when its faces are in the surface model. | An inner part (a tank in the bus) is normal; only its facets counting as exposed is wrong. |
| MR-4 | The checks and the zero-mass list are shown in the Measure and check and Mass report tabs only, not in the editor's message list, `derive()` warnings, `validate` or the CLI. | The stock models of 50 templates hold many 0 kg detail parts and embedded parts (a baffle in its star tracker) by design; warnings everywhere would bury real problems. No output, file or result changes. |
| MR-5 | `DerivedPart.mass_properties` holds each counted part's placed mass properties; `equipment.named_point_masses` gives the equipment's with names. The report's rows add up to `DerivedModel.computed` exactly. | One source for the total and its rows; the derived values are unchanged (same bodies, same order). |
| MR-6 | The report's JSON is a superset of the mass import's JSON (the same keys for the total about its centre of mass, tensor form) plus `format`, `spacecraft`, `reference_point_m`, `inertia_about_reference_kg_m2` and `parts`. Its CSV is exactly the import's `quantity,value` form. The parts table is a separate CSV with a header row. They are not listed on Exports › All exports: that page's list is fixed by its test (25 exports), so adding one is left to a change that updates the list on purpose. | Both round-trip through **Import file** (ME-13: hand the same numbers to the systems engineer and back). A new export file, no file-format change. |
| MR-7 | Volumes and areas of shapes are the closed forms (pi r^2 h for a cylinder); a mesh's are its triangles', with no volume when it is not closed. "From density" works for solid parts only and uses the model's own material before the library's, as the re-entry estimate does. | Matches the exact mass properties; a shell needs a wall thickness the model does not hold. |
| MR-8 | The header strip carries the two apply switches (same widgets and model fields as before); the Use tab keeps the note on what the next run takes and the `.obj` export. | ME-12: what OK changes is in view. |
| MR-9 | The Mass report and Measure and check tabs refresh after a recompute only while shown, and when shown again; the measured line is dropped when the tab is left. | Design rule 6: the checks take up to about 30 ms on template 48; a hidden line would go stale. |

## 3D model editor: placement helpers (2026-12-17)

Model editor review 2026-12, slice S5 (finding ME-06). New `model3d/placement.py` and `gui/model_placement.py`.

| ID | Decision | Rationale |
|---|---|---|
| PL-1 | Every helper writes only `position_b_m` and `rotation_deg`; nothing about how a part was placed is stored. | No file-format change; the result is what a user could type, and the review said "placement helpers that write the same two fields". |
| PL-2 | Faces are the six faces of a part's bounding box in its own frame (`+x` ... `-z`), for shapes and mesh parts alike. | One rule for every part; a mesh's own faces change with the mesh. |
| PL-3 | "Place against" turns the part by the smallest rotation that makes its face look opposite to the target face, then moves it so the face centres meet (or, "keep", only along the normal), plus the gap along the target's outward normal. | Predictable: a part already facing the right way does not turn. |
| PL-4 | Euler angles come back from the matrix as `R = Rz(yaw) Ry(pitch) Rx(roll)`, rounded to 1e-9 deg; quarter turns are snapped to exact matrices first, so 90 is stored as 90. At pitch +/-90 deg roll is 0. | No 89.99999999999999 in a saved file. |
| PL-5 | A mirror copy is placed with `M R L_y` (M the body reflection, L_y the part's own y reflection): every shape is symmetric about its own x-z plane, so this is the exact mirror image with a proper rotation. A mesh part also gets its y scale negated, which mirrors any mesh exactly (the winding is reversed by the existing negative-scale rule). A box's `+y` and `-y` face settings swap; face properties are copied. | No new "mirrored" flag in the format; works for any rotation and any mesh. |
| PL-6 | The mirror copy's name swaps `+plane` and `-plane` ("panel +y" becomes "panel -y"), else gets " mirror"; its `source_id` is cleared and it gets no stowed pose or equipment. | The usual naming of twin parts; a re-import does not match a user's copy. |
| PL-7 | Turn shortcuts Ctrl+[ and Ctrl+] (window-wide in the editor), shown in the buttons' tooltips. | Design rule 5; they were free in the editor. |

## 3D model editor: workers and the per-part derive cache (2026-12-17)

Model editor review 2026-12, slice S8 (finding ME-10). New `gui/model_worker.py`; `model3d/model.py` (cache), `model3d/measure.py` (culling), the editor, its view and its check tab.

| ID | Decision | Rationale |
|---|---|---|
| PF-1 | `MeshCache` keeps each part as placed (body mesh and named faces), keyed by everything they depend on: the shape and its dimensions, sides and segments, or the mesh file version, group, scale and distribution; the part's name, placed position and rotation, `in_surface_model` and excluded faces. The mass is not in the key: it is scaled and placed on every derive, as before. Only the keys the last derive used are kept. | One edit re-places one part; dragging a part through many positions keeps one placement per part. The same computations in the same order give bit-identical results (checked on every template, deployed and stowed, and by a test). |
| PF-2 | A derive holds the cache's lock from start to end. | The editor derives in a worker and, for OK and undo, on the GUI thread with one cache. |
| PF-3 | The editor derives in a worker when the last derive took longer than 50 ms or the model's mesh files are larger than 2 MB; otherwise at once, as before. `recompute_now()` stays synchronous and drops any worker result still to come; OK and undo use it. | Design rule 6. Small models (all the templates) behave exactly as before, and tests keep calling `recompute_now()`. |
| PF-4 | One serial worker per kind of job (`SerialWorker`): a newer job replaces the one waiting, only the newest result is shown, and a cancel drops the result. | Typing in a field asks for many derives; only the last one matters. The pattern of `monte_carlo_insight.InsightComputer`. |
| PF-5 | The button **Import .obj...** reads the file in the worker (`start_import`) and offers **Cancel**; `import_obj()` stays synchronous and takes an already read file. A file that cannot be read is said as before ("Could not import ..."). | ME-10 asked for progress and cancel. The reader cannot be interrupted, so Cancel drops its result; Import waits until the read is done or cancelled, so a second click cannot import twice. |
| PF-6 | The view builds its figure in a worker above 50 000 triangles; the check tab runs its checks and a measurement in workers above the same count (of the model, or of the two parts measured). | 200 000 triangles took 0.17 s to build and write as a figure and 0.56 s to check. |
| PF-7 | `measure.distance` first cuts each mesh down to the triangles whose boxes come within a bound of the other mesh's box; the bound is the distance between two surface vertices, the nearest pair of up to 1000 samples of each. A mesh that keeps every triangle is used as it is. | Exact: the closest points, or a crossing, lie in triangles within the bound. A 192 720-triangle hull against a 12-triangle cap went from 4.1 s to 0.17 s. |

## 3D model editor: STEP files (2026-12-17)

Model editor review 2026-12, slice S11. `model3d/mesh_files.read_step`; ICD-11 section 5.3.11.7.

| ID | Decision | Rationale |
|---|---|---|
| ST-1 | The STEP reader is cascadio 0.1.1 (MIT), in a new optional extra `step`, pinned exactly; the installers, the `.deb` and the setup program leave it out. | Recommended on the S11 card and taken under the owner's standing permission. The hard rule puts new dependencies in the `gui` extra; this one stays out of every install by default instead, because its wheel is about 28 MB and contains Open CASCADE (LGPL-2.1 with the OCCT exception), which the installers then never bundle. cadquery-ocp would be about 100 MB. |
| ST-2 | CI's test job installs the `step` extra (cascadio pinned in `constraints-dev.txt`), so the real STEP tests run there and pip-audit checks it; the Windows jobs do not. | Evidence that the reader works, without a skipped test in CI. The tests that need it use `pytest.importorskip`, so a plain install still passes. |
| ST-3 | STEP goes through cascadio to a `.glb` in memory, read by the existing glTF reader; the mesh record keeps the `.step` path. | One reader of node trees, names and colours; no temporary files; the scenario names the source the user chose. |
| ST-4 | A STEP file is read in metres (cascadio writes metres, whatever the file's unit) and keeps its own axes; the import fixes `units: m` and asks only for the up axis. | Measured: a 1000 mm box reads 1.0 m long, and the axes are not turned to glTF's +Y. |
| ST-5 | Meshing: relative deflection 0.002 of the edge length and 0.15 rad between facets on a curve (42 sides on a cylinder, 0.4 % less volume); one thread (`use_parallel=False`). | Mass properties within half a percent at any model size; the editor already reads in a worker, and one thread keeps the GUI's other workers responsive. |
| ST-6 | A model with a STEP mesh is always derived in the worker, and the file is meshed again when the scenario opens (no cache on disk). | Meshing takes longer than design rule 6's 50 ms; a cache file would be a new file format. |
| ST-7 | No reader installed: the import stops with an ObjError that names the install command and the formats that need nothing (glTF, STL, `.obj`). | The user learns the fix where the problem shows. |

## 3D model editor: STL and glTF files (2026-12-17)

Model editor review 2026-12, slice S10. New `model3d/mesh_files.py`; ICD-11 sections 5.3.11.4 to 5.3.11.6.

| ID | Decision | Rationale |
|---|---|---|
| MF-1 | The reader is chosen by the mesh file's extension (`.obj`, `.stl`, `.gltf`, `.glb`, any case); `ModelMeshConfig` gets no `format` field. | No file-format change, as the review proposed; a renamed file would not read anyway. |
| MF-2 | Own readers and writer with numpy only, no new dependency. | The formats are small and documented; the `.obj` reader set the pattern; no licence or packaging work. |
| MF-3 | An STL file is binary when its size is 84 + 50 n (n at byte 80), whatever its header says; otherwise text starting with `solid`. Corners at the same point are joined. | Many exporters start a binary header with "solid"; joining keeps a closed solid closed for the mass properties. |
| MF-4 | glTF is read in metres with +Y up and the model records `units: m`, `up_axis: y`; the import dialog shows them and does not let them change. | The glTF specification fixes both; asking would invite a wrong answer. |
| MF-5 | One part per glTF node with a mesh (primitives joined), with the whole node transform chain applied; a mirroring transform reverses the winding. Only triangle primitives; points and lines are left out with a warning. | A CAD export's assembly tree maps to parts; the parts land where the file puts them. |
| MF-6 | Buffers only from the `.glb`, `data:` URIs or files in the `.gltf`'s own folder; required mesh-compression extensions and sparse accessors are refused with the reason. | The `mtllib` rule (no arbitrary paths). Draco and meshopt need decoders this app does not have. |
| MF-7 | glTF export: one node, mesh and material per part; float32 positions with min and max, uint32 indices, the body's +z as glTF's +y. `.gltf` keeps its buffer as a `data:` URI so the export is one file. | What viewers expect; one file to share. |
| MF-8 | The buttons are now **Import mesh...** and **Export mesh...**; the Exports page row says "OBJ and MTL, or glTF". The export keeps its export-log kind `model_obj`. | The labels name what they now do; one row per export, as the Exports page lists it. |

## Release GUI smoke test ends from outside (2026-12-17)

F12-21 changed the test children that open a `MainWindow`: the test
stops them from outside. The GUI smoke step of the release workflow's
Windows job did not change then. It still ended its own process with
`TerminateProcess`. In the Windows test jobs on 2026-12-16 (runs
49775130863 and 49777652313), that call hung or crashed after the check
had passed.

- **F12-22. The release workflow's Windows GUI smoke test uses the
  marker pattern of F12-21.** The new script `packaging/gui_smoke.py`
  runs with the runner's Python and starts the installed Python as a
  child. The child opens the main window and checks the version and the
  Inter font. Then it prints a marker and waits on its standard input. The script
  stops the child on the marker (`tests/marker_child.py`, `Popen.kill`).
- An exit, a crash or a hang (300 s) before the marker fails the step,
  with the exit code and the child's standard error. The exit after the
  marker is not checked. **Why:** a check that has
  passed must not fail on the exit of the process, and a self-ended
  process hung or crashed on Windows. The Linux job's check keeps
  `os._exit`, which skips the exit teardown on Linux and has not failed.

## Live SIL panel and "Stop above" (FSW review SW-15, 2026-12-17)

| ID | Decision | Rationale |
|---|---|---|
| SW15-1 | The live state (`sil.runner.LiveState`) is built in the progress callback that `run_live` already calls, and sent to the GUI by the run worker's new `sil_live` signal | No new thread or timer; the run's own progress chunks set the update rate, as for the other live plots |
| SW15-2 | The live plots use the comparator's samples (the same times as the report's residuals), with the program's commands sampled at those times; the commands are not added to the report | No format change; at most `MAX_SAMPLES` points per signal however long the run is |
| SW15-3 | "Stop above" compares each step's largest residual, in each signal's own unit, with one value; a step over it ends the run through the failure path (`SilRunError`, phase "step", with that step's inputs) | The same report, Last inputs tab and saved files as any failed run; a limit per signal can come later if users ask |
| SW15-4 | "Stop above" has no CLI flag; the CLI keeps `--max-error`, which checks the whole run at the end | A CI check wants every residual over the limit, not the first; the CLI's options and exit statuses stay as they are |
| SW15-5 | "Stop above" is off by default and is remembered per scenario and spacecraft with the other choices (SW09-1) | An unchanged default keeps every existing run as it was |

## SIL run record and offline replay (FSW review SW-08, 2026-12-17)

| ID | Decision | Rationale |
|---|---|---|
| SW08-1 | Every SIL run started in the app is recorded, also a failed or stopped one; the command line records only with the new `--trace-dir DIR` | The owner's standing permission took the recommended option of the decision card: a failed run can then always be replayed under a debugger, and CI runs write nothing new unless asked |
| SW08-2 | The app keeps the newest 10 recorded runs in `~/.spacemissionstudio/sil-runs/<UTC time>_<spacecraft>/`, folders only for the user (0700 on POSIX); older ones are deleted when a new run starts | Disk use stays bounded (about 27 MB per one-day run of template 06); the time first in the name sorts the runs |
| SW08-3 | The traces use the export's own trace format (`SMSFTRC1`, `fsw_trace.h`): `inputs.trace` (kind 1, the RESET inputs then each STEP), `outputs.trace` and `reference.trace` (kind 2); the record count is written into the header when the recorder closes | `fsw_host replay` and `fsw_adapter_host replay` read them as they are; no new format; a run that stopped is still a complete file |
| SW08-4 | A dropped step (its answer missed the deadline) has no port written in `outputs.trace`; `reference.trace` has every step | The program's late answer was not received; every input step keeps its reference, so `--expect reference.trace` lines up |
| SW08-5 | The folder also holds `report.json` (as `--report`) and `fsw.log` (the program's whole output, kept also after a run that passed); the report's JSON is unchanged (`SilReport.trace_dir` is in memory only) | One folder has all that a replay or a bug report needs; no report format change |
| SW08-6 | Replay Offline runs `<program> replay inputs.trace replayed.trace --expect outputs.trace` in a QProcess, after checking that the program's SHA-256 is still the run's | Never freezes (design rule 6); only the program the user trusted for the run is started again (security analysis S-15) |

## SIL timing and remembered SIL choices (FSW review SW-04, SW-09, 2026-12-17)

| ID | Decision | Rationale |
|---|---|---|
| SW04-1 | The GUI shows jitter as p99 - p50; the report's JSON keeps `jitter_s` as the standard deviation, and the CLI summary is unchanged | A report and CLI output change is an output change; the page is where the misleading number was read (FSW-UX-10) |
| SW04-2 | The histogram is kept in the in-memory report only (`SilReport.histograms`, removed by `to_json`), with 40 bins spaced evenly in log(time) | No format change; host stalls lie decades above the median, so linear bins would put every step in one bar |
| SW04-3 | The Timing tab uses the Monte Carlo view's `InsightPlot`, made the first time the tab is shown | One Plotly page component; a web view costs a Chromium renderer (design rule 6) |
| SW04-4 | Times in the Timing table are all in microseconds, three significant figures, never in exponent form | One unit per column header (design rule 4); round trips and step times differ by decades |
| SW09-1 | The program, link, deadline, timeout and wrapper are kept per scenario identity (`scenario_id`, else the file path) and spacecraft, in `settings.ini` under a hashed group `sil_run/<hash>` | Settings only, never the scenario file (review: no format change); the hash keeps paths and names out of the key syntax |
| SW09-2 | They are saved when Run accepts the form, not on each edit | "The last run's choices" is what the review asks for; a half-typed path is never remembered |
| SW09-3 | The trust tick and debug mode are never remembered | Security analysis S-15: each program is trusted in each form; debug mode makes the timing non-representative and must be a deliberate choice |
| SW09-4 | A remembered program that is no longer a file falls back to the export's build | The form always offers a runnable default |

## Start-up: Home first (2026-12-17)

Burki asked for the home screen review's optional follow-up: Home shown in under 1.5 s. HOME-9 had left that target open at 2.5 s. Measured offscreen on Linux, 4 CPUs, develop aa49263: the process reached its first event loop turn after 2.65 s (imports 0.57 s, `MainWindow()` 2.0 s).

| ID | Decision | Rationale |
|---|---|---|
| START-1 | The main window is built in two steps. `MainWindow(defer_areas=True)` builds the first screen (the rail, Home, the top bar, the menus, the Inspector, Trace and Problems panels and the status bar, with the work areas' "No scenario open" state) and builds the rest (every other area's screen, their commands' links, the full `_set_scenario_open(False)`, the splitters, the start-up checks) once the window's first expose is handled, or after `_FINISH_BUILD_AFTER_MS` (1 s) at the latest. Anything that asks for a part of the rest first (a command, a signal, a test) builds it at once (`MainWindow.__getattr__`). Only `gui/app.py` passes `defer_areas`; `MainWindow()` still builds the whole window in one step, so every test and script sees the window as before. `when_built()` runs the start-up's "At start" step and the garbage collector's freeze after the rest. | Rule 2 of the home screen review (show Home quickly). Measured with `scripts/measure_start_up.py`: Home painted 0.95-1.1 s after the process starts (was 2.65 s), the whole window built after 2.6-2.9 s (unchanged). The safety net keeps behaviour the same however early a user or a signal reaches a part of the rest. |
| START-2 | Why the build was slow: the app's style sheet. Each widget put into a parent restyles its whole subtree (Qt's `inheritStyle`), so building the window sent 20,660 style-change events to its 3,916 widgets; without a sheet `MainWindow()` takes 0.8 s instead of 2.3 s. Setting the sheet after the build was tried and rejected: it saves about 1 s overall, but some size hints read during the build differ (the shell's 1084 px against 1054 px), a layout change. | The cause is written down, and the option that changes the layout is not taken (change no behaviour). |
| START-3 | The rest is built in one step right after the first paint (about 1.6 s on the GUI thread, as before the window showed), not area by area on first open. The areas are linked by signals, shared views (Thermal in three places, the time cursor, the banners) and commands; building them apart would change the order of those links. A key press in that moment waits, as a key press did before the window showed. | Simplest change that meets the target without changing what the areas do. Per-area building stays possible later. |
| START-4 | Commands whose action a view makes (Run this case, the three Budgets actions, the eight time cursor keys) keep their place with `ActionRegistry.reserve()`: a disabled stand-in in the registry and the menus, until `adopt()` puts the view's action in the same place. Commands that only carry a view as data (the analyses and tools, Explain, the Pointing, Scenario and export commands) get their data when the views are built; their handlers build the rest first. The breakout views' names come from `MainWindow._BREAKOUT_VIEWS`. | The menus, the palette's order and the shortcut list are the same as before (tested). |
| START-5 | With a scenario file to open (`spacemissionstudio gui my.json`), the app builds the window in one step: the file opens in the other areas at once. | Nothing to gain by waiting, and the file manager's start stays as it was. |
| START-6 | The timing check: `tests/gui/test_start_up.py` checks the first screen takes under 40 % of the whole window's build time, with the app's look (best of three, TEST-1; about 20 % here), and that a window built in two steps ends equal to one built at once (commands, menus, areas, panels, top bar). `scripts/measure_start_up.py` measures the times in a new process per start. | A ratio does not change with a runner's speed; the absolute times are machine-dependent and are written here and in the changelog. |
| START-7 | The first screen holds a hidden `QQuickWidget` stand-in until the rest is built. The rest holds web views (Results, Compare), and a web view needs an OpenGL, Direct3D or Metal window. A window first made for plain widgets was made again when the first view arrived. Checked on X11 (Xvfb): the window's native window changed and the keyboard focus left the start button. With the stand-in, the window is made right when it is shown, as when the views were built before it showed. The stand-in costs no measurable time; `PySide6.QtQuickWidgets` is loaded with the web views anyway. | A second native window would flicker and lose the focus on a user's desktop (change no behaviour). Found by comparing the first screen with the whole window in screenshots and a focus probe. |

## Thermal case matrix (thermal review R6, TW-06 to TW-09, 2026-12-17)

Thermal wave 2, slice R6 (TH-04), under the owner's standing permission
and the recommended option of the wave's decision card ("all opt-in,
results unchanged").

- **TW-06 Four optional case fields, section version 3.** `epoch_utc`,
  `beta_extreme` (`highest`, `lowest`), `beta_target_deg` and `attitude`;
  at most one of the first three. The section is written as version 3
  only when a case sets one (TW-01's rule). Rationale: no template uses
  them, so every template saves, hashes and computes as before.
- **TW-07 A short Basilisk pass per flown case, not a rotated copy of the
  run.** The spacecraft alone, 1.5 to 2 orbits (not longer than the run),
  initial elements with the node and the argument of periapsis moved by
  their J2 secular rates, anomaly kept; cached by epoch and attitude.
  Rationale: the run's own models (eclipse, attitude control, the albedo
  map's planet orientation) give the fluxes, as for the run; a pass of a
  few seconds is cheap next to the solve. The other spacecraft, the
  Mission Sequence, the operations plan, the Monte Carlo and the formation
  controllers are left out: they belong to the mission, not to one
  thermal case.
- **TW-08 The beta search and the note.** A year from the run's epoch,
  6-hour steps refined to 10 minutes, with the node's J2 drift and the
  Astronomical Almanac's low-precision Sun; the extremes are of |beta|.
  A hot or cold preset case that flies the run gets a note (not a
  finding) when the year's extreme |beta| is more than 10 degrees away.
  Rationale: a note informs without adding Problems rows to existing
  models (template 33 is 7.6 degrees from its extreme, so it gets none).
- **TW-09 Earth only.** The drift and the beta search use Earth's
  constants and the Sun as seen from Earth; a flown case on another
  central body is refused with its name.

## Thermal model generation dialog (TG-01, 2026-12-17)

- **TG-01 Generate opens a dialog with a live mesh preview; nothing is
  saved.** The owner asked for more control while generating (2026-12-17
  12:03Z) and chose "Dialog with preview, nothing saved" on the thread's
  card (12:20Z). Model choices: element size (Auto, about 4000 elements,
  or typed), contact coefficient (bare joint, filled joint or typed),
  contact conductors for touching parts and for enclosed parts. Per part:
  include, node name (parts given one name share a node; contacts inside
  it are dropped, contacts to another node summed), element size,
  shell thickness and conductivity, the node's material and a coating
  for all its faces. A node of several parts takes their smallest
  element size and the first thickness and conductivity given. The
  model and the preview's figure with its JSON (about 50 ms for 2500
  elements) are made in a `SerialWorker`, about 0.3 s after the last
  change; Generate is enabled only for a current
  preview. The choices go into the section's usual records, so the file
  format does not change. Rationale: the owner's choice; a saved recipe
  would change the format and can come later. `thermal --generate`
  keeps only `--element-size`.

## Thermal worst case and review margins (thermal review R5, TW-01 to TW-05, 2026-12-17)

Thermal wave 2, slice R5 (TH-05, TH-09). The owner's standing permission
(2026-12-13) covers the choices below; the decision card of 2026-12-17
recommended "all opt-in, results unchanged".

- **TW-01 Section version 2, written only when needed.** `margins` is new
  and optional, so `thermal.version` steps to 2 and the scenario schema
  stays at 10. `from_dict` reads versions 1 and 2 as the current one;
  `compact` writes the lowest version that holds what the section sets
  (`required_version`, `VERSION_FEATURES`). Margins at their defaults are
  not written. Rationale: every template saves and hashes as before
  (tests/test_scenario_hashes.py), and an older app refuses only a file
  that uses margins.
- **TW-02 The worst case is over every case.** The coldest and the hottest
  temperature of a node are taken over all cases, not only the cases
  named or preset cold and hot. Rationale: a custom case (safe mode, end
  of life) can drive a node, and nothing is left out by a naming rule.
- **TW-03 One uncertainty margin for the whole model, default 0 K.** It is
  added to the hottest and taken from the coldest temperature, and the
  margins, the status (each case's and the worst case's) and the new
  finding `thermal.margin` use the predicted range. Limit events on the
  Timeline and the `thermal.limit` findings stay on the computed
  temperatures. Rationale: 0 keeps every verdict of earlier versions
  (review D-3); ECSS practice (about 10 K before a thermal balance test)
  is one value in the editor. A per-node margin is left for later.
- **TW-04 No template sets margins.** Rationale: golden files and template
  hashes stay byte-identical (CLAUDE.md hard rule).
- **TW-05 The worst-case table is its own table.** `records.tables`, which
  the golden files read, is unchanged; the record gets
  `results.worst_case` and the exports `thermal_worst_case.csv`. The last
  study (sweep or sensitivity) stays on the page over a solve, goes into
  `thermal.json` as `studies` and saves as CSV; a study of another
  spacecraft is dropped. Interactive plots with eclipse bands (TH-10, Low)
  stay for a later slice.

## Thermal ray-traced radiation (thermal review R8, TW-10 to TW-13, 2026-12-17)

Thermal wave 2, slice R8, under the owner's standing permission and the
recommended option of the wave's decision card ("all opt-in, results
unchanged"). Review decision D-4 is answered the same way: off by
default for every model, and no template turns it on.

- **TW-10 `radiation` options, section version 4, off by default.**
  `shading`, `exchange` (booleans), `shading_samples` (16 to 4096, 64)
  and `view_factor_rays` (100 to 200000, 4000). Written only when an
  option is on (TW-01's rule), and only the ray counts that differ from
  the defaults. Rationale: the results change when it is on, so every
  template keeps its golden files, hashes and results.
- **TW-11 Shading of the direct sunlight only, one cast per Sun direction
  within 1 degree.** The lit fraction multiplies the solar term
  (`Environment.fluxes(shading=)`, the T-06 hook); albedo and planetary
  infrared are not shaded. Rationale: direct sunlight is the large term
  that a deployed part blocks; grouping directions keeps a turning
  spacecraft at one cast per degree (template 33: 11 casts, about 0.1 s).
  A hit on the face's own convex part is a grazing ray's rounding and is
  not a shadow.
- **TW-12 Monte Carlo view factors on the outer faces, Gebhart exchange,
  symmetric links.** Cosine-distributed rays from stratified points on
  each face, a fixed seed; a hit is put on the face of the nearest
  sample point of the part it meets. Each face's emission to space is cut
  to `B_space` (`FacetOptics.space_view`); two nodes get one link
  `(G_ij + G_ji) / 2`. Rationale: the solver already takes radiative links
  between nodes, so the exchange needs no solver change; making the link
  symmetric removes the Monte Carlo imbalance and conserves energy. The
  shares of every face still sum to 1.
- **TW-13 What is not traced.** Flexible arrays (not in the ray-cast
  scene, T-37), inner faces (the typed radiative links stay, with a note
  when a pair has both), a face in no node (a ray that meets it is lost
  to space, as that face's own heat is). Rationale: each needs data the
  model does not have yet (a moving scene, inner geometry, the face's
  node); the notes and the limitations page say so.
- **The rules `thermal.shading` and `thermal.margin` name no
  parameter.** `Rule.parameter` names a registered tuning parameter, and
  `thermal.margins.uncertainty_k` and `thermal.radiation.shading` are
  scenario fields: the rule text names them instead.
  `tests/test_findings.py` requires a registered name.

## Template recreatability (audit TR, 2026-12-17)

| ID | Decision | Rationale |
|---|---|---|
| TR-1 | A template is recreatable when every value it sets can be given in a form row of the app, starting from a blank scenario. The Advanced JSON box of a device or the JSON page does not count, and neither does a value that the app derives (a 3D model's mass properties and facets) or writes as a record (imports, presets, value marks) | The owner, 2026-12-17: a template the user cannot make again "makes no sense". The JSON routes need the user to know the key names |
| TR-2 | `tests/gui/test_template_recreatability.py` opens each template's devices and attitude parameters in their forms and fails when a key is left to the JSON box | `test_field_editability.py` proves a free-key field (`params`) with any one key, so a missing row for another key passed |
| TR-3 | Help › Template files opens the folder above `templates/` (it holds `templates/` and `meshes/`), like Help › PDF documents opens its folder; the 3D model editor's Import dialog keeps its start folder | The template's mesh lives in the installed package, which a user cannot guess. The static file dialog stays, so the tests that answer it stay as they are |

## Lifetime against altitude (template recreatability TR-04, 2026-12-18)

| ID | Decision | Rationale |
|---|---|---|
| LS-1 | The sweep is a group of the End of Life page (**Lifetime against altitude**), under the estimate's inputs, and not a general parameter sweep of any field | It is the sweep the example and the audit name; the page already holds the inputs (solar activity, drag coefficient, look ahead) that the sweep takes. A general sweep needs a design of its own |
| LS-2 | Each altitude starts from the scenario's start, with no deorbit burn and the scenario's propellant (End of last run, Lower perigee to and Set to are not used) | The example's natural lifetime; a run's final state belongs to one altitude only |
| LS-3 | The altitude is the semi-major axis less `constants.EARTH_EQUATORIAL_RADIUS_M`; the eccentricity and the other elements stay | The radius every other altitude in the app uses (the altitude trade, the decay plot) |
| LS-4 | Keep Sun-synchronous is ticked when the orbit is within 0.05 deg of its Sun-synchronous inclination, as the altitude trade decides; the user can change it | The altitude trade's rule, now visible and changeable |
| LS-5 | Altitudes are typed as a comma list in km; empty gives five around the spacecraft's own, 50 km apart (`propellant_budget.default_altitudes_km`); at most 50 | The altitude trade's field and default, so the two sweeps read the same; at about 6 s each, 50 is about five minutes |
| LS-6 | The altitudes run one after the other in one worker thread, with progress and Cancel; an altitude that fails keeps its reason in the notes and the sweep goes on | A few seconds each; a process pool (as the altitude trade has) is not needed for that |
| LS-7 | `examples/altitude_lifetime_sweep.py` calls `engine.lifetime_sweep`. Its numbers move by 0.01 to 0.02 years (the radius of LS-3 in place of 6378 km); `docs/changes.md` records it | The owner asked that every example be recreatable in the app: the same code gives the same numbers. The app's own results do not change; the golden files are byte-identical |
| LS-8 | A stale sweep reads "not current" in its rule columns, with the stale banner, as the estimate does | Audit 2026-12 HF-02 |

## TM-10 The meshed solver stays off the BLAS thread pool (2026-12-18)

**Context.** After the meshed templates (TM-07) the Linux test shard
that runs the golden outputs went from 24-38 min to past the 90 min
limit. The thermal analyses of templates 33, 34 and 48 stalled in
`np.linalg.inv` inside `Preconditioner.inverse_for`. Measured: one
186-node inverse 2.5 ms alone and 0.7 s with three other solves running;
template 48's first case 8-12 s alone and 57 s with four side by side.
numpy's OpenBLAS runs LAPACK and matrix products on its own threads, and
those threads wait on one another when the processors are shared.

**Decision.** `thermal.sparse` makes the kept inverse by Gauss-Jordan
elimination in numpy's own loops (`spd_inverse`, about 8 ms for 186
nodes, no pivoting because the matrix is positive definite), applies it
with `np.einsum` instead of `@`, and takes norms as `sqrt(r @ r)` (the
same value as `np.linalg.norm`, a vector product stays single-threaded).
No thread setting is changed (numpy has no call for it, and the app
should not change how other code uses BLAS).

**Consequences.** The same case takes about 12 s with four side by side.
Solutions differ from before by 2e-11 K at most (the preconditioner
changes the rounding, not the tolerance); the golden outputs are
unchanged. `tests/test_thermal_mesh.py` makes a kept inverse with
`np.linalg` switched off.

**Rationale.** The cause was the thread pool, not the algorithm: the
same solve single-threaded was as fast as before. A long-test tier for
the meshed templates would have hidden the slowdown that users also
see when the app runs a Monte Carlo batch or other programs.

## Every GUI test collects garbage on the GUI thread (SRelD K-44, K44-14, 2026-12-18)

- **K44-14. The fixture `_garbage_collected_on_the_gui_thread` applies to
  every test in `tests/gui`, not only to the tests marked
  `requires_gui`.** 24 files there had no mark, so Python's automatic
  collection stayed on while they ran. A worker thread that passed the
  collector's threshold then freed widgets that earlier tests in the
  same process had dropped, while the GUI thread used them. The nightly
  Windows run on develop fe3e4f8 (job 155003185785) crashed so in
  `test_thermal_pages.py::test_generate_fills_the_tables_from_the_3d_model_and_keeps_the_rest`:
  0xC0000005, the preview worker of the Generate dialog in
  `thermal.mesh.build`, the GUI thread delivering a posted event,
  "Garbage-collecting", a null pointer written in `Py_Dealloc`. The app
  is not affected: it turns the automatic collection off at its start
  (`background_threads.install`). Rationale: a GUI test runs as the app
  does; a missing mark must not bring the crash back.
  `tests/gui/test_collection_on_the_gui_thread.py` has no mark on
  purpose and checks it: before this change its preview test saw a few
  hundred collections in the worker (threshold 100).
- **The Generate dialog's `done()` stops its preview timer and cancels
  its two workers.** A change just before Generate or Cancel left the
  300 ms timer running: the preview started in the closed dialog, and
  the dialog's deletion (`deleteLater` on `finished`) then waited on the
  GUI thread until that job ended (up to about a second for a detailed
  model). The job running at the close ends unseen. Rationale: nothing
  starts in a closed dialog; no result, file format or simulation
  changes.

## Attitude control sizing and margin tools (42 review I42-02 to I42-04, 2026-12-18)

The ideas came from NASA's 42 simulator (review
`reviews/42-inspiration-2026-12.md`). 42 is under NOSA 1.3, so only the
published methods are used; no 42 code or data is in the app.

- **ACT-1. The gains read-out is the small-angle, continuous loop.**
  `w_n = sqrt(K / (4 I))` and `zeta = P / sqrt(I K)`, because the MRP is a
  quarter of the angle near zero error. The settling time is computed
  from the exact free response (2 % band), not from the 4 / (zeta w_n)
  rule, which is 30 % off near zeta = 1. Rationale: the formulas are
  textbook and need no run.
- **ACT-2. The read-out uses the diagonal moments.** The products of
  inertia are left out. The spacecraft page uses the form's moments (as
  its "Applied while unticked" legend does); Control margins uses the
  flight software's inertia, with the arrays. Rationale: the axes that
  the user sees.
- **ACT-3. Two warnings, no finding.** A natural frequency above a tenth
  of the flight software rate (the usual ten samples per period), and a
  damping ratio below 0.3. Rationale: the read-out is advice; no rule
  could be sourced that would make it a design finding.
- **ACT-4. The margin stage is a Python module given to the builders in
  the controller's place.** `engine.loop_margin.LoopMargin` has the
  attributes that `engine.fsw` reads from `mrpFeedback` (`ModelTag`,
  `cmdTorqueOutMsg`), so `engine.fsw` does not change. It is added to
  the task between the controller and the actuators. With gain 1 and no
  delay every series is identical to the run without it (tested for
  ideal torque, wheels and thrusters). It is built only for the test.
  Rationale: no change to any other run.
- **ACT-5. A run is judged by its error's envelope.** Four windows after
  the baseline has settled; stable when the last window's largest error
  is below half of the first's, or below the noise floor (three times
  the baseline's final level plus 1 µrad). Each run gets a small extra
  initial body rate (1 deg times w_n), so a run that starts on its
  reference is still excited. Rationale: simple, and it found the delay
  margin within one step of the closed form.
- **ACT-6. The search.** Gain by 3 dB steps from 1 to 10 (20 dB) and down
  to 0.25 (-12 dB), then halving to 0.5 dB. Delay in whole steps, from
  half the predicted margin, doubling, then bisecting to one step or 2 %.
  The margins are the largest stable values found. Rationale: about 20
  runs; a "> 20 dB" upper gain margin is the honest answer for a rigid
  body under PD control.
- **ACT-7. The test's settings live on the page and on the command line,
  not in the scenario.** Rationale: no format change.
- **ACT-8. The page is Software › Control margins.** The attitude loop is
  flight software. Rationale: the area already holds the flight
  software's projects and SIL runs.
- **ACT-9. The sizing splits the momentum over whole orbits.** The secular
  torque is the momentum change over the whole orbits divided by their
  time; the cyclic amplitude is half the peak-to-peak of the rest. The
  wheels need the cyclic amplitude times one plus the margin; the time
  between dumps is what is left over the secular torque, from a dump to
  zero. The rods need `|T_sec| / B_min`. Rationale: the classic method;
  a wheel kept at the centre of its swing. Each sizing figure has a trace;
  the run's report holds the needed momentum and the time between dumps
  at margin 0, and Results › Model analyses makes their traces again at
  the margin it shows.
- **ACT-10. The sizing margin is 0 % by default and adds no finding.**
  Rationale: decision D-18 found no margin to source; existing findings
  and results do not change. The record gains the key
  `disturbances.sizing` (a new output; no value already there changes).

## Attitude timeline (AT-1 to AT-8, 2026-12-18)

Idea I42-01 of the review of NASA's 42 simulator
(`/mnt/project-files/reviews/42-inspiration-2026-12.md`); the owner chose
"Big features first" on 2026-12-18, which approves the schema step. 42 is
under NOSA 1.3, which is not compatible with the EUPL: the app takes the
idea and published methods only, no 42 code.

- **AT-1: a new `fsw_mode` `"attitudeTimeline"` with a new list
  `SpacecraftConfig.attitude_timeline`, schema version 13.** The list is
  written only when it is set, and the 12 to 13 step only sets the
  version. **Why:** a mode keeps the existing modes and files as they
  are; a separate list, not `fsw_params`, gets typed records, validation
  and field help like every other section.
- **AT-2: each entry is a primary axis on a target and a secondary axis
  toward a second target (TRIAD).** **Why:** two vectors fix every
  pointing that operators ask for (nadir with yaw steering, Sun with a
  roll target, a station with the arrays toward the Sun) and need no
  quaternions in the file. The axes must be at least 1 deg apart.
- **AT-3: starts are a time (once) or an event edge (each time): eclipse
  entry/exit, pass start/end of a station, periapsis, apoapsis. The
  entry that started last is in force; in one step, the lower entry in
  the list wins; one entry must start at 0 s.** **Why:** a rule an
  operator can predict from the table alone. The eclipse rule is the
  Events tab's (sunlight below 1), so the two always agree.
- **AT-4: the app's own Python `SysModel` writes Basilisk's `AttRefMsg`,
  followed by `attTrackingError` and `mrpFeedback` as for `hillPoint`.**
  **Why:** Basilisk has no module that switches references by events;
  the existing controller, gains and actuators stay as they are.
- **AT-5: the reference rate is a central difference of [RN] over 0.5 s
  on each side, with the positions propagated over that span; the
  angular acceleration is zero.** **Why:** no lag of one step and no
  analytic rate for each pair of targets. Nadir with the orbit normal
  matches `hillPoint` to 2e-7 (MRP) on template 06. Cost: about 0.3 ms
  for each dynamics step.
- **AT-6: pass events read the access messages of the step before.**
  **Why:** the access modules are built after every spacecraft; the
  reference runs in the spacecraft's flight software. A pass event can
  come one dynamics step late.
- **AT-7: parallel targets (|P x S| < 1e-6) keep the secondary direction
  of the step before and are counted in
  `<sc>.attitude_timeline.degenerate`.** **Why:** the attitude stays
  continuous; the count shows the user where it happened.
- **AT-8: the run records `<sc>.attitude_timeline.entry` (1 for the
  first entry, 0 none), `.primary_error_deg`, `.secondary_error_deg` and
  `.degenerate`; the Events tab shows "attitude entry N" mode events.**
  **Why:** the events read the result only, which holds numbers, not
  names; the number is the entry's row in the table. No new template:
  the 42 threads for Sun-tracking arrays and crosslinks also add schema
  steps, and an example template follows when they are in.

## Results › Sky View, the body-frame sky (idea I42-18, 2026-12-18)

- **SKY-1. The view computes its directions when it is shown and keeps
  nothing.** `analyses/sky_view.py` builds the sky from the run's
  geometry (`run_geometry`) and the blinding rule of
  `analyses/blinding.py`; it adds no series to a run and writes no file.
  Rationale: the 42 review said "no format or results change"; the
  series it needs (position, attitude) are in every run with attitude.
- **SKY-2. A Sun or Moon the run did not record is computed with ERFA**
  (already a dependency): `epv00` for the Sun from the Earth, `plan94`
  from Mercury, Venus, Mars and Jupiter, `moon98` for the Moon about the
  Earth. Against the SPICE states of template 32 the computed Sun is
  0.000001° and the Moon 0.0003° off. A note says which bodies were
  computed. Rationale: a run records the Sun and the Moon only for a
  model or thermal analysis; without them the view would be empty for
  most runs.
- **SKY-3. Hammer's equal-area projection of the body sphere, seen from
  inside (a sky chart), with a chosen body axis in the middle.** At
  first the axis nearest the first item with exclusion angles, so the
  map's back edge does not cut it. Rationale: equal area keeps the share
  of the sky a cone covers honest; a sky chart is how a sensor's view
  is read; a line across the back edge is cut there.
- **SKY-4. Drawn with QPainter, not Plotly.** The map is a widget of its
  own (`gui/sky_view_widget.py`), with no web view. The fields of view
  and the Earth's disc are rasters of the map's directions; the lines,
  the paths and the labels are painted. A full redraw takes about 40 ms
  and a time cursor move about 8 ms (1280 x 900, template 32). Rationale:
  no `QWebEngineView` to create lazily, and the 3D View's files
  (`model_view_widget.py`, `mission_view_widget.py`) stay untouched.
- **SKY-5. The sky is drawn as the 3D View draws space: black in every
  theme**, with the depicted colours of the Sun, the atmosphere and a
  plain body (the Moon), and the items in the categorical palette's dark
  steps (`theme/sky_view_style.py`). Paths are faint at the start of the
  run and full at its end instead of a colour scale, so each body keeps
  its own colour; the Sun's path is dotted in umbra. Exclusion cones are
  dashed (Sun), dotted (central body) or dash-dot (Moon). With more than
  two fields of view each fill is fainter, so the sky under eight
  overlapping sun-sensor cones still shows.
- **SKY-6. The tab is there only for a run with a sky to show**: a
  spacecraft with a recorded attitude and an item that looks at the sky
  (a star tracker, sun sensor, camera or antenna, or any item with
  exclusion angles). It sits after the 3D View and comes and goes as
  Model Analyses does. Rationale: the Results tabs already fill a
  typical window; a run without such an item has nothing to compare the
  paths against.
- **SKY-7. The shares are of the samples, as Results › Model Analyses
  gives them**, and for an item without exclusion angles but with a
  field of view, the share with the lit Sun inside it (coarse sun
  sensors). Rationale: the two views give the same numbers for the
  same run.
- **SKY-8. Template 32's star tracker has exclusion angles, and the
  template runs the sensor blinding analysis** (Burki, 2026-12-19: "Add
  them to 32"): Sun 30°, the Earth's limb 20° with 100 km of atmosphere,
  the Moon 10°, common values for a small-satellite star tracker. Only
  new outputs: the blinding series and events (`docs/changes.md`).
  Rationale: the Sky View and the blinding analysis need an example
  with exclusion cones; no template had one.

## Basilisk's Canary build turned off (CI-6, 2026-12-18)

- **Decision CI-6: "Canary Build" is turned off in the repository
  settings; its file does not change.** The owner chose it on
  2026-12-18. `canary.yml` builds the Basilisk framework from source
  with the newest dependencies and its documentation, on every pull
  request to `develop`. SpaceMissionStudio installs `bsk==2.12.0` from
  PyPI and does not use that build. "Enable workflow" on the workflow's
  Actions page (Actions > Canary Build > ... > Enable workflow) turns it
  on again. **Why:** after CI-5 the SpaceMissionStudio checks take about
  30 minutes, and Canary, at 37 to 55 minutes, set the pace of every
  pull request. As with "Pull Request" (CI-2), the file stays as
  upstream has it, so a sync with Basilisk stays clean.

## CI test shards by measured time (CI-5, 2026-12-18)

- **Decision CI-5: the test shards are made from measured test times.**
  `--shard K/N` (`tests/shards.py`) no longer puts a test in shard
  `crc32(node ID) mod N + 1` (CI-3). It reads
  `tests/shard_durations.json`: per platform, the seconds of each test
  that took 1 s or more in CI; any other test counts as 0.3 s. Longest
  first, each test goes to the shard with the least time so far (ties:
  the lower shard). Every process computes the same split from the same
  collected tests, so the shards stay disjoint and complete. The
  `timing` tests, which CI runs in a step of their own, are shared out
  on their own, so each shard has some (a step with no test fails with
  pytest's exit status 5). In each
  shard the tests of 30 s or more start first, and CI runs xdist with
  `--dist worksteal`, so an idle worker takes queued tests from a busy
  one. The Linux `test` job has 4 shards (was 2) and the Windows
  `platforms` job 5 (was 3). `pytest --record-durations PATH` writes each
  test's time; the "Test times" step prints the slowest tests and a
  `DURATION` line per test of a second or more, and warns about a test
  of a minute or more that the file does not know.
  `scripts/test_durations.py update` refreshes the file from those logs.
  **Why:** each push waited about 70 minutes for CI. The hash put a few
  long tests together: in December 2026 one Windows shard took 41 to 73
  minutes while another took 17, and Linux 50 to 69 against 25 to 29.
  The job set-up is 2 to 3 minutes, so caching would gain little.
- **One BLAS thread per test process in CI.** The `test` and
  `platforms` jobs set `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1`.
  **Why:** the xdist workers already keep every processor busy. With the
  long tests started first, the meshed thermal goldens (33, 34, 48) ran
  side by side and took about twice as long on Linux (template 34's
  golden 349 s alone, 658 s together): numpy's OpenBLAS starts a thread
  per processor in each worker, and the threads wait on one another
  (TM-10 found the same in the solver). The users' runs keep numpy's
  default.
- **Template 34's claim test is two tests, and repeats 2 Monte Carlo
  runs, not all 20.**
  `test_34_the_wings_turn_with_the_run_and_the_monte_carlo_keeps_the_battery_in_range`
  is now `test_34_the_wings_turn_with_the_run_and_every_case_keeps_the_battery_in_range`
  (the run and the three cases) and
  `test_34_the_hot_case_monte_carlo_keeps_the_battery_under_its_limit_and_repeats_by_seed`
  (the 20-run Monte Carlo), with the same checks. The old test showed
  that the same seed gives the same temperatures by solving the 20 runs
  a second time. The new one solves the first two runs again (the draws
  are made in run order from the seed, so they are the same draws) and
  compares them with the first two rows. The full reproducibility check
  stays in `tests/test_thermal_studies.py`. **Why:** the one test took
  23 minutes on a Linux runner and 43 on Windows, more than a whole
  shard's share. Measured locally: 25 minutes before; 11 and 5 minutes
  after, and the two run side by side. No simulation result changes.
- **The tests before a failure are in the log.** With
  `SMS_CRASH_EVIDENCE_DIR` set (CI), the controller prints, for each
  failed test, the tests its process started before it (section "tests
  before each failure", at most 40). **Why:** with new shards and work
  stealing, a test can share a process with other tests than before; a
  failure that depends on an earlier test is found from that list.
- **The theme puts its own style back under a style sheet.**
  `apply_theme` now checks that the app style it set is still in place
  even while a style sheet is set (Qt then reports the sheet's style,
  not ours). If something else replaced the style, for example a test
  teardown that calls `setStyle("Fusion")` with the sheet still on, the
  theme sets its style again. **Why:** without it, the dialog fit
  filter in that style stopped running, and later dialog tests in the
  same process found dialogs taller than the screen. The new shards
  put tests in a different order, which showed it on Windows (#502).

## A closed window does not wait for its worker's job (SRelD K-44, K44-15, 2026-12-18)

- **K44-15. The jobs of every `model_worker.SerialWorker` run in one pool
  of the module, which no window owns.** Before, each worker had its own
  `QThreadPool`, a Qt child of the worker and so of its window. Qt's
  deletion of a pool waits for its running job, on the GUI thread: the
  3D model editor closed during a long file read (a STEP export, review
  ME-10) froze the whole window until the read ended (follow-up of
  K44-14, PR #499). Now the window is deleted at once, the job ends
  later, and its result goes nowhere: the module calls the worker only
  while its Qt object lives. A worker still runs one job at a time, as
  before. Rationale: design rule 6 (never freeze); no result, file
  format or simulation changes.
- **The module keeps each job, what it refers to and its result (or its
  exception) until the GUI thread has seen the job end.** The worker
  thread lets go of its own references before it reports the end, so
  the last reference always goes on the GUI thread. Before, the pool let
  the job go in its thread: a widget that only a job still held would
  have been freed there, the crash class of K-44. Rationale: K-44's rule
  (Qt objects are freed on the GUI thread) also holds for a job whose
  window went.
- **The application waits for the jobs still running when it quits**
  (`aboutToQuit` -> `model_worker.wait_for_all`), so no worker thread
  runs Python while the interpreter shuts down. A quit during a long
  read waits for it, as the closed editor did before. The pool runs at
  most `MAX_THREADS` (64) jobs at once, more than the open windows'
  workers need; it makes a thread only when a job needs one. Rationale:
  the simplest safe end; a cancellable read is a larger change.

## Links between two terminals (XL-1 to XL-6, 2026-12-18)

- **Decision XL-1: a link is a scenario-level list `links` of
  `LinkConfig` (schema 12), evaluated after the run by
  `engine/links.py` from the recorded states, not by a Basilisk
  module.** Each link has a transmitter and a receiver (spacecraft or
  ground station, at least one spacecraft) and its own radio settings.
  The idea comes from NASA's 42 simulator (review idea I42-17); 42's
  code is NOSA 1.3, so only the idea and public equations are used, no
  code and no data. **Why:** a link needs both ends' states, which the
  run already records; a post-run computation runs in milliseconds,
  changes no simulation result, and works the same for a long run's
  segments.
- **Decision XL-2: light time by fixed-point iteration, the transmitter
  backdated by a second-order Taylor step; Doppler from the classical
  one-way equation; relativistic terms left out.** **Why:** four steps
  converge to well under 1 ns for any Solar System link; the Taylor step
  avoids interpolating between samples 30 s apart; the left-out terms
  are about 1 Hz at S band in low Earth orbit, below what the app's other
  models resolve.
- **Decision XL-3: in view between two spacecraft means the segment
  clears the central body's equatorial radius plus
  `grazing_altitude_km`, and each of `occulting_bodies` (spheres at
  their recorded ephemeris); a ground end uses its station's pass.**
  **Why:** the station's pass already applies the geodetic elevation
  mask (audit SIM-05), so a downlink is in view exactly when the
  existing access says so; a sphere is enough for the blocking test.
- **Decision XL-4: the margin uses the existing link equation
  (`link_budget.margin_at_one_metre_db`) with fixed gains, and a link
  closes at `link.required_margin_db`.** **Why:** one link equation in the
  app; antenna patterns and pointing on a link are left for later (the
  manual lists them as not modelled).
- **Decision XL-5: data volume counts each link's own data; a relay
  does not store and forward.** **Why:** the simplest correct reading of
  "data-volume accounting for relays": the volume each hop could carry.
  A store-and-forward model would need a memory on the relay and a rule
  for what it sends first.
- **Decision XL-6: template 49 flies orbit only, degree-10 gravity, one
  day at 30 s.** **Why:** the links need only trajectories; the run takes
  about 3 s, so the golden test stays fast.

## Documentation screenshots for 2.29.0 (2026-12-18)

- **DS-1. The capture script gives Qt an offscreen screen of at least
  1920 x 1080 px.** The offscreen platform's own screen is 800 x 800 px,
  and Qt cuts a wider dialog to it. So the pictures showed the 3D model
  editor, the IDM-CIC import and the Customize dialog cramped. The
  script writes a screen configuration to a temporary folder and points
  `QT_QPA_PLATFORM` at it, only on the plain `offscreen` platform.
  Rationale: the dialogs open at the sizes users see; no app code
  changes.
- **DS-2. The thermal map shows template 33 as it opens: the hottest
  temperatures over the run, 12 bands, Plasma, auto range.** Template 48
  takes about 10 minutes to solve offscreen against 4 for template 33,
  and its picture is not clearer. Rationale: the default view is the
  one a user sees first.
- **DS-3. The Help menu is drawn on the main window's picture.** The
  menu is a window of its own, so `window.grab()` leaves it out; the
  script paints `menu.grab()` where the menu opened. Rationale: one
  picture shows where **Template files** is.
- **DS-4. The new pictures go in the how-to pages, and only the Help
  menu goes in the user manual.** The manual's images are copied into
  the package (`scripts/sync_help.py`). Rationale: the installers stay
  small.

## Libration-point orbits (LP-1 to LP-9, 2026-12-18)

The owner picked "Halo and Lyapunov orbits" on 2026-12-18 (42 review idea
I42-12): Sun-Earth and Earth-Moon L1 and L2, halo and planar Lyapunov,
rotating-frame results, one template, no station keeping yet.

- **LP-1: published methods only, own code.** The libration points solve
  the collinear quintic, the first guess is Richardson's (1980)
  third-order halo solution or the series' planar orbit, and Howell's
  (1984) differential correction with the state transition matrix makes
  the orbit periodic (two perpendicular crossings of the x-z plane). No
  code or data of NASA's 42 (NOSA) and no GMAT code. **Why:** the licence
  rule of the 42 review; the methods are textbook material.
- **LP-2: numpy only, own Dormand-Prince 5(4) integrator.** SciPy is not a
  dependency; a fixed-tolerance (1e-12) adaptive integrator with Newton
  refinement of the plane crossings is about 150 lines. **Why:** no new
  dependency (hard rule).
- **LP-3: the amplitude is the corrected orbit's.** A halo's amplitude is
  its largest out-of-plane distance from the point, a Lyapunov orbit's its
  largest distance along x, both measured on the corrected orbit (at its
  extremes, not on samples), and a secant iteration with natural-parameter
  continuation from 0.1 gamma reaches it. **Why:** the user gets the size
  they typed, not Richardson's linear amplitude, which differs by up to
  tens of percent for large orbits; continuation finds large orbits a
  direct correction misses.
- **LP-4: the instantaneous pulsating rotating frame.** The normalised
  state goes into EME2000 with the primaries' relative position, velocity,
  distance and its rate at the epoch (DE430 through Basilisk's SPICE), and
  the Sun-Earth system's smaller primary is the Earth-Moon barycentre.
  The amplitude is at the mean distance and scales with the real one.
  **Why:** the standard way to start a CR3BP orbit in the real ephemeris;
  the run then starts on the orbit's real geometry.
- **LP-5: no ephemeris-model correction and no station keeping.** The run
  propagates the CR3BP start state with real gravity, so the spacecraft
  leaves the orbit, typically within one revolution. The run says so: a
  `libration.departed` warning at 1.5 times the orbit's largest distance
  from the point. **Why:** the owner's choice of scope; station keeping is
  the follow-up.
- **LP-6: six flat `orbit.libration_*` fields, written only for the new
  type.** As the other types, the orbit stays one flat record; to_dict
  drops the six fields for the other types. **Why:** every existing file
  and hash stays as it was; only the schema version line changes.
- **LP-7: the run needs the Earth as central body and the system's other
  body as a third body** (validation). **Why:** the start state is
  Earth-centred, and without the Sun (Moon) the orbit has no libration
  point.
- **LP-8: the rotating-frame results are made after the run**
  (`engine.libration_series`), from `position_N` and the DE430 states at
  each sample, cached between chunks of a live run; a long run makes them
  again over the whole run. Frame R is added to the frame definitions.
  **Why:** no Basilisk module needed; the same ephemeris as the run.
- **LP-9: the editor does not convert to or from the type and has no
  live preview.** The three-body solution takes 0.3 to 5 s, more than the
  50 ms the GUI thread may take; the run gives the start state, the note
  the period. A trajectory view (x-y, x-z, y-z projections) is a
  follow-up; the plots show x, y and z in the rotating frame against time.
- **LP-10: template 50, a Sun-Earth L2 halo orbit for 120 days.** A
  500 kg observatory on a 300,000 km northern halo, with the Sun and the
  Moon, orbit only, a 600 s step and hourly records (about 5 s for the two
  segments). In "Deep space and navigation", first. The distance from L2
  stays between 340,000 and 730,000 km for 90 days and reaches about
  970,000 km at day 120; a 150-day run gets the departure warning at day
  130. **Why:** 120 days shows the halo and its drift without a warning in
  the shipped template; the description tells the user how to see the
  warning. Its whole 120 days is a long golden case
  (`tests/golden/long/`). It is numbered 50 because PR 510 adds template
  49; if this merges first it keeps 50 and 49 follows.
- **LP-11: a 600 s step limit when every spacecraft flies a Sun-Earth
  libration-point orbit** (`checks.long_step_libration_s`, in place of
  `checks.long_step_s` for `step.long`). Measured over ten days on a
  300,000 km Sun-Earth L2 halo against a 10 s step: 0.1 m at 60 s, 14 m at
  600 s, 479 m at 1800 s and 7.0 km at 3600 s. Earth-Moon orbits keep
  60 s: a 15,000 km Earth-Moon L2 halo was 125 m off at 60 s and 13 km at
  600 s (the Moon's position is held over each step). **Why:** at a 60 s
  step a 120-day Sun-Earth run takes about 50 s instead of 5 s for no
  accuracy that matters 1.5 million km out. Checks of every other
  scenario are unchanged.
- **LP-12: the orbit type control's TLE button says "TLE"**; its tooltip,
  the type list and every message keep "Two-Line Element (TLE)". The
  libration page's frame line wraps. **Why:** with a fourth button the
  control was the widest thing on the spacecraft page and seven
  templates' pages scrolled sideways at 1280 x 720
  (`tests/gui/test_forms.py`).
- **LP-13: a run records frame R and "N -> R" in its provenance only
  when a spacecraft flies a libration-point orbit**
  (`engine.frames.for_run`). **Why:** every other run's record, and so
  every other golden fingerprint, stays as it was.
- **LP-14: schema version 14** (`_migrate_13_to_14` only sets the
  version). PRs 508, 510 and 509 took 11, 12 and 13 first; the templates
  change only on their version line. **Why:** a file with a libration-point orbit must not
  open in a version that does not know the type.

## One Thermal workspace (thermal coherence review S2, TCW-1 to TCW-7, 2026-12-18)

The owner chose "All four, triangles opt-in" on 2026-12-18, which
includes slice S2 (`reviews/thermal-coherence-2026-12.md`, section 5).

- **TCW-1: the list follows the work: Overview, Model, Cases, Solve,
  Results, Studies.** Model and Cases are the thermal editor's tabs
  (Cases and Solver make Cases, named "Cases and Monte Carlo" and
  "Margins and solver"); Results is the thermal page's tabs but Studies,
  which is its own node (TC-11). A tab the editor gains later (the mesh
  workbench of slice S3) becomes a node of Model by itself. **Why:** the
  review found the job spread over nine places (TC-07). Run › Thermal
  and Results › Thermal stay as places of the same page: nothing that
  users reach today goes away.
- **TCW-2: Model shows the Scenario Editor's own Thermal model section,
  moved, not a second editor.** `SharedTab` takes a view that is already
  a tab of its first place, and `forget()` ends a sharing.
  `ScenarioEditorWidget.thermal_form(name)` builds the spacecraft's form
  through that section. The section goes back to its form when another
  area shows, so the Scenario Editor and the Problems panel find it
  there. A form built again (an edit made outside it, Undo) deletes its
  section; Model then borrows the new form's. **Why:** one set of
  widgets: edits, validation, Undo and problem marks work as they did,
  and nothing is built twice. The first open builds the form (about
  0.35 s for template 33, as the Scenario area takes).
- **TCW-3: Edit thermal model opens Thermal › Model; Thermal Results opens
  Thermal › Results.** The Scenario tree's Thermal model node is
  unchanged. **Why:** TC-07, the editor left the area.
- **TCW-4: the workflow strip has four steps and one next step.** Each
  step is a button with its status icon and words (never the colour
  alone); a click opens its page. The next-step button is secondary: the
  top bar's Run stays the one accent (UI-03). Run and solve remembers the
  run it started ("Run 5") and solves when that run is on the thermal
  page; a later run ends the wait (that run failed, or was another
  mode). The strip reads the page through `ThermalWidget.page_state()`
  and follows its Solve button's state, its analysis and its findings.
- **TCW-5: kept solves are for the session only.** One per run (its
  result) and spacecraft, at most 8 (each holds its temperature
  series), and only those of the scenario opened. A thermal page cleared
  on a run and spacecraft with a kept solve shows it again by itself.
  Nothing is written. **Why:** TC-09 without a file change; storing a
  solve with its run is slice S6.
- **TCW-6: one name for each page.** User texts say Thermal › Solve,
  Results or Studies; "Run › Thermal" stays only as the tab's name in
  Run.
- **TCW-7: the Solve node asks the page for its Solve monitor** (slice S1,
  `show_monitor`) and the Results and Studies nodes for its results
  (`show_results`), when the page has them. Before the first solve the
  monitor is empty. The Solve node then leaves the page as it is, with
  its Solve button or its results.
- **TCW-8: a window that Qt enlarges at show is centred again**
  (`breakout.Breakouts.detach`). The minimum size read before show can
  be smaller than the one Qt applies at show (Windows fonts). Polishing
  first did not change the size read on Linux. So the window is centred
  again after show when its size changed. This applies only to a window
  that was centred: not a saved rectangle, Wayland or a maximised window.

## Proximity operations: relative motion of two spacecraft (I42-13, 2026-12-18)

- **PX-1. The relative states are worked out after the run, from its
  `position_N` and `velocity_N` series, and never added to the run's
  results** (`engine/relative_motion.py`). Rationale: the review asked
  for no format change; adding series for every pair would change the
  golden files of the templates with two spacecraft or more, the Plots
  list and every export. The page and its CSV give the same numbers.
- **PX-2. The frame is the chief's Hill frame H of `engine.frames`**
  (x radial out, y along-track, z orbit normal; Basilisk's `hillFrame`
  and `rv2hill` convention, Schaub and Junkins section 14.3), labelled
  with the proximity-operations names R-bar, V-bar and H-bar. The
  velocity is seen in the turning frame, with the frame's rate
  `|h| / |r|^2` about the orbit normal only, as `rv2hill`. R-bar is
  drawn up, away from the central body. Rationale: one frame name in the
  whole app; a test checks the states against `rv2hill` and against the
  Clohessy-Wiltshire solution of two independently integrated orbits.
- **PX-3. The keep-out sphere's radius is a view setting**, kept in the
  app's `settings.ini` (`relative_motion/keep_out_m`, 200 m to start),
  not in the scenario. Rationale: the review asked for "a view setting
  only"; a scenario field would be a schema step for a display choice.
- **PX-4. A separate page, Results › Relative Motion, not a mode of the
  3D View.** The chief-centred view is a Plotly 3D figure (the
  `InsightPlot` web view the Monte Carlo and SIL pages use), shown after
  the 3D View tab only while the run has two spacecraft or more.
  Rationale: the 3D View's files belong to the thermal 3D readouts work
  (thermal coherence S4); Plotly gives the grid, axis titles with units
  and true-to-scale axes (`aspectmode: data`) without new code.
- **PX-5. The page starts with a formation follower and its chief**
  (an ROE formation's or phasing keeping's `chief_spacecraft`), else the
  first two spacecraft in the scenario's order. Rationale: the pair a
  formation scenario is about.
- **PX-6. Lengths show in metres up to a greatest range of 10 km, in km
  from there.** Rationale: proximity operations are read in metres; a
  phasing pair tens of km apart reads better in km.
- **PX-7. A deputy recorded at other times than the chief is
  interpolated linearly onto the chief's samples where both exist, and
  the page says so in a note.** Rationale: the usual run records every
  spacecraft at the same times, so this is only a fallback; a note keeps
  it from being silent.
- **PX-8. Written from published methods only** (Clohessy and Wiltshire
  1960; Schaub and Junkins), not from NASA 42's code, whose NOSA 1.3
  licence is not compatible with the EUPL (42 review, section 6).

## Sun-tracking solar arrays (42 review I42-05, SAD-1 to SAD-7, 2026-12-18)

- **SAD-1. A drive is three flat fields of `SolarArrayConfig`
  (`drive`, `drive_max_rate_deg_s`, `drive_initial_angle_deg`), each
  written only when it differs from its default (`fixed`, 0.5 deg/s,
  0 deg); schema version 11, a migration that only sets the version.**
  The owner approved the schema step on the 42 card ("Big features
  first", 2026-12-18). Rationale: flat fields fit the array table and
  the wizard; leaving defaults out keeps every template's text and
  scenario hash apart from the version line, as at the steps to 6-10.
  With the step, 2.29.0 refuses a drive file by its version instead of
  by an unknown field.
- **SAD-2. The drive turns about the deploy direction (the boom axis)
  toward the true Sun direction in the body frame, from the ephemeris
  and the attitude, also in eclipse and whatever the attitude control
  does.** Its target is the angle about the axis from the cell normal to
  the Sun with its part along the axis removed (Basilisk
  `solarArrayReference`'s maximum power mode; 42's
  `PointGimbalToTarget` as an idea only, no code: 42 is NOSA 1.3). A
  Sun-tracking array needs `sun` in the third bodies. Rationale: the
  simplest model that a real one-axis drive matches; it does not depend
  on an FSW mode, and SMS's navigation has no error by default.
- **SAD-3. The drive turns without end stops (a slip ring) and the short
  way round, at no more than its maximum rate; within 0.5 deg of the
  axis it stops.** Rationale: most one-axis array drives on Earth
  orbiters turn continuously; 0.5 deg/s is a typical slew limit, and a
  rate of 0.06 deg/s (one turn an orbit) is what tracking needs in low
  Earth orbit. End stops and two-axis drives are later work.
- **SAD-4. A rate loop, not an angle servo: the effector's axis-1 damper
  acts on the rate less the commanded rate (`k1 = 0`,
  `c1 = J 2 pi 0.2 Hz`, `J = m w^2 / 12`), and the Python module
  `engine.array_drive.SolarArrayDrive` commands the target's rate plus
  0.2 /s (at most 0.5 / step) times the angle still to go, limited to the
  maximum rate.** A first trial with a spring-damper servo toward a
  rate-limited angle overshot the rate by 38 % at the start of a slew.
  The rate loop approaches the command from below, so the drive never
  turns faster than its maximum (tested to 0.1 %), and with the target's
  rate fed forward it holds the best angle within 0.05 deg.
- **SAD-5. An array with a drive is Basilisk's
  `spinningBodyTwoDOFStateEffector`: body 1 the drive, without mass;
  body 2 the panel, on the same hinge spring and damper as before; its
  flexing is recorded from `spinningBodyOutMsgs[1]` under the same
  series names.** A "fixed" drive with an angle is locked
  (`motorLockInMsg`). An array without a drive stays the
  `hingedRigidBodyStateEffector`, so no result of an existing scenario
  changes. The flight software's inertia stays that of the arrays at
  drive angle 0 (the nominal one; the panel's own inertia about its long
  axis is all that turns). Rationale: Basilisk's own two-axis body, no
  framework change; the panels' mass and inertia move with them and act
  on the hub.
- **SAD-6. The thermal model turns a driven array's faces by the
  recorded drive angle, then tips them by the deflection about the
  turned hinge; before a run, and in the meshed model, the array starts
  at its initial drive angle.** Rationale: the faces follow the panel as
  the power does (T-37's rule).
- **SAD-7. The 3D view does not turn the model's parts with the
  drive.** Model parts are not linked to arrays (the view does not show
  the hinge's flexing either); the manual says so. Rationale: a link
  between parts and arrays is a schema change of its own.

## The thermal 3D viewer with readouts (thermal coherence review S4, TV-01..08, 2026-12-18)

- **TV-01. One scale, the case's whole range, shared by both views.**
  Auto range spans the coldest to the hottest drawn element of the case
  over every time (`thermal_map.CaseField.low_c`/`high_c`), in every
  colour mode, and Results › 3D View takes the viewer's bands, palette
  and fixed range through one application object
  (`thermal_readouts.scale_settings`), not through the main window.
  Rationale: review TC-06 (the same bus in two colours); a colour must
  mean one temperature while the view plays. Before, auto range spanned
  the values shown (the hottest map's own range); a fixed range still
  gives that view.
- **TV-02. Results › 3D View draws a meshed case's thermal elements
  instead of the model while it shows temperatures.** The elements'
  triangles go to the page once, in the body frame; per frame the page
  takes the nearest of at most 400 case samples and paints each element
  in its band (`mission_view_widget.element_field`, bands as bytes:
  about 1.6 MB for 4000 elements). No interpolation between samples: a
  thermal sample is 10 to 60 s apart, finer than a band. Rationale: per
  element on the same scale as the viewer, at a size the page loads in
  a second. A lumped case keeps colouring the model's parts.
- **TV-03. `temperature_frames` without a choice keeps its T-42
  gradient.** The GUI always passes the viewer's choice; the function's
  old table stays for its callers and tests. Rationale: no public
  behaviour of the function changes.
- **TV-04. The readouts always read the time bar; moving it or Play
  switches Colour by to At a time.** Rationale: a time chosen means its
  temperatures; the colours over the run stay one click away. A pinned
  label gives the temperature at the time bar in every mode.
- **TV-05. Labels are Plotly scene annotations.** The hottest and
  coldest marks and the pinned labels do not add traces, so the figure's
  traces stay the mesh, the edges and the legend. In a mode over the run
  the marks name what they mark ("Highest maximum", "Lowest mean").
  Rationale: the existing figure contract; annotations follow the
  camera in Plotly.
- **TV-06. A node's status is a word with a Lucide icon; its margin is
  to the nearer operating limit now** (survival without operating
  limits; negative outside), as `thermal.results.limit_status` words a
  range. Rationale: CLAUDE.md design rule 1 (colour never alone).
- **TV-07. Pinning is on Run › Thermal › 3D model only.** Results › 3D
  View has the readouts without the Label column. Rationale: the 3D
  View draws in three.js with its own labels; one place to pin keeps
  the views simple.
- **TV-08. Choosing temperatures on the 3D View from Whole orbit
  switches to Follow that spacecraft.** Rationale: review TC-05 (the
  spacecraft was a dot); any other view the user chose is kept.

## Thermal mesh workbench (MW-01 to MW-05, 2026-12-18)

Thermal coherence review slice S3 (TC-03, TC-04). The owner chose "All
four, triangles opt-in" on 2026-12-18, which approves the format change.

- **Decision MW-01: thermal section version 6, opt-in; the Generate
  dialog's choices are kept as the section's `generation`.** Version 6
  adds `mesh.element_type`, `mesh.face_sizes_m` and `generation`; each is
  written only when used (`element_type` "quad" and empty face sizes are
  not written), so a version 5 model saves byte for byte as before and
  the templates stay byte-identical. **Keep these choices for the next
  Generate** is on by default, so Generate again starts from the user's
  choices (TC-03's likely error: losing them). Its tooltip says that the
  file then needs version 6. A kept choice for a part no longer in the 3D
  model is passed over and named in the dialog, not refused, so deleting
  a part never makes a scenario invalid. A part's node named as the
  part's own is kept as "" (the default). Generate again keeps the face
  sizes of a node that keeps its name, on its parts. **Why:** the
  simplest form that remembers the choices; opt-in keeps older files
  and results as they are.
- **Decision MW-02: triangles split each element from its first corner;
  a sphere's and an imported mesh's triangles are cut into n x n
  triangles, n = ceil(longest edge / size).** Each skin keeps its face
  name, so face entries, coatings and materials apply as before. A
  triangle cut from a curved face takes its own normal, wound like the
  face's outward normal. With quadrilaterals an imported mesh stays one
  element per face (its note now says triangles cut it to size), so no
  version 5 result changes. A node in triangles has about twice the
  elements at the same size and slightly different temperatures (a test
  holds them within a quarter of the spread of the quadrilaterals' on a
  box heated on one side). **Why:** uniform subdivision keeps the
  elements of one face corner to corner; a mesher (Delaunay, advancing
  front) is a dependency and a larger change (S5 later).
- **Decision MW-03: `face_sizes_m` keys are "part:face" (a face or a face
  group such as "sides") or "part"; elements of faces cut to different
  sizes are joined along the length their edges share.** A face takes its
  own size, else its group's, else the part's, else the node's. A panel
  and a flexible array take the finer of their two sides (their elements
  have both). `meshed.sizes_of` gives a plain size for a version 5 mesh
  and a `thermal.mesh.Cut` otherwise; `edges` runs the shared-length pass
  only for the parts in `MeshModel.irregular` (face sizes or triangles),
  so a version 5 model is cut and joined bit for bit as before. **Why:**
  without the pass, a finer face would be cut off from its neighbours
  (their edges no longer meet corner to corner).
- **Decision MW-04: the Mesh tab is the second tab, after Nodes, and
  edits the Nodes table's cells.** Its node table mirrors the Nodes
  table's mesh cells (one model, two views), so the section has one
  source. The face sizes are a hidden, read-only Nodes column of a new
  kind "H" (JSON edited elsewhere), edited in the Mesh tab's own table.
  The first meshed node is selected when the tab fills, so its face sizes
  show at once. A problem on `nodes[...].mesh...` opens the Mesh tab on
  that node. **Why:** the 3D view is a `QWebEngineView`, made when the
  tab is first shown (CLAUDE.md rule 6); as the first tab it would be
  made each time the thermal page opens.
- **Decision MW-05: an element's size is its longest edge, its aspect
  ratio the longest over the shortest edge.** The table shows the
  smallest and largest element and the worst aspect per node. **Why:**
  the longest edge is what the element size bounds; the edge ratio is the
  simplest measure that is 1 for a square and grows for slivers.

## The thermal Solve monitor (thermal coherence review S1, TSM-1..6, 2026-12-18)

- **TSM-1. The engine reports to a monitor held in a context variable
  (`thermal.progress`), not through new solver arguments.** The solver
  is called from the analysis, sweeps, sizing and the Monte Carlo; a
  context variable reaches every orbit and sizing step without changing
  one signature, and each thread (the GUI's worker) sees only its own.
  Without a monitor a report returns at once. Rationale: the smallest
  change; results are bit-identical with and without a monitor (test).
- **TSM-2. A report is also the Cancel checkpoint.** Cancel takes effect
  at the next orbit, sizing step or stage (well under a second on the
  templates), and raises `SolveCancelled` out of the analysis; the cases
  solved before it are kept. The integration loop itself has no
  checkpoint. Rationale: cooperative, no thread killed, no half-solved
  case shown.
- **TSM-3. Heater sizing runs its many nested solves quietly.** Their
  orbits and stages are not reported one by one (thousands of lines);
  each sizing step is, with the power tried and its margin to the
  setpoint. Rationale: sizing is about 80 % of a solve's time on
  template 33 (226 s with, 47 s without), so its steps must show, but
  not its inner orbits.
- **TSM-4. `analysis.analyse` gains `on_case` and `on_failure`.**
  `on_case` gets the analysis of the cases solved so far after each
  case; with `on_failure` a case that cannot be solved is reported and
  the others are still solved. Without them, `analyse` behaves as
  before (the command line and `api.thermal` still stop at the first
  failing case). Rationale: public behaviour unchanged.
- **TSM-5. The monitor is a page of the thermal page's stack, not a new
  tab.** It shows while a solve runs and stays reachable from **Solve
  log** after it; the tab list, the Thermal area's sections and every
  file Save... writes stay as they were. The log is exported with its
  own **Export log...** (one Save... per page, UI-44), as a text file
  with the spacecraft, the run and the start time at its top. Rationale:
  no output or format change.
- **TSM-6. The time left is estimated from the cases already solved**
  (their mean time), not at all before the first case ends, and not
  while the running case is past 95 % of that mean: then the bar turns
  busy and shows only the time elapsed. Rationale: the orbits a
  periodic start needs, and the sizing steps, are not known in advance
  (cold safe mode on template 33 takes 50 orbits, the other cases 11),
  and a guess from nothing, or a "99 %, 0:01 left" for minutes, would
  mislead.

## Wheel imbalance jitter in the pointing budget (2026-12-18)

Review idea I42-06 (`reviews/42-inspiration-2026-12.md`). The idea only:
no code or data of NASA's 42. The model is Basilisk's `JitterSimple`.

- **WJ-1. The imbalance is the wheel's params `U_s` [kg·m] and `U_d`
  [kg·m²], with Basilisk's names; no schema step.** `engine.fsw` sets
  them on the wheel that `rwFactory.create()` returns, because
  `create()` takes no argument for them. A params key was accepted
  before and ignored, so every file opens and runs as before. Without
  them, a named wheel model keeps its factory values; a `custom` wheel
  has none. Rationale: the params map is open, and no template sets
  either key (a test checks it).
- **WJ-2. The estimate is the rigid-hub swing `a_k = |I^-1 (u, v)|_k`,
  which does not depend on the speed.** The torque grows with
  `Omega^2` and the hub's response falls with `Omega^2`. The speed gives
  only the period. Rationale: closed form, no run, no Basilisk in the
  GUI.
- **WJ-3. The attitude loop is left out of the estimate; a wheel below
  10 times the loop's natural frequency gets a note.** The loop runs at
  the flight software rate and has a bandwidth far below a wheel's
  frequency. Below it, the loop makes the jitter smaller. Rationale: the
  value stays on the safe side, and the note tells when it is coarse.
- **WJ-4. The speed is the magnetic momentum management's bias speed
  when it is set and not zero, else the start speed `Omega`, else TBD.**
  Rationale: the bias speed is where the wheel stays in operation; a TBD
  period follows the budget's rule (PE-8).
- **WJ-5. One periodic, sinusoidal performance contributor per wheel,
  named "WHEEL imbalance jitter", with no mean.** The spread per axis is
  `a_k` [arcsec] with its source; the period is `60 / rpm` with its
  source. Add Wheel Jitter adds a wheel once, by name. Wheels at one
  speed stay independent (root-sum-square), because their phases are
  not known. Rationale: the budget's own window rules (PE-7) then apply,
  with no new field in the format.
- **WJ-6. The check run (`wheel-jitter --run`) is for the command line
  only.** It runs the hub and its `JitterSimple` wheels with no gravity
  and no flight software. It takes 64 steps per period of the fastest
  wheel and lasts 60 periods of the slowest, at least 1 s. A least-squares fit of a
  quadratic plus each wheel tone gives the measured amplitude.
  Rationale: it checks the estimate on the real dynamics; on template
  12 the two agree to 1.3 % or better.
- **WJ-7. Mission runs and the templates do not change.** A run's step
  is too long for a wheel tone, so nothing turns `JitterSimple` on. The
  golden files stay byte-identical. Rationale: results change only when
  a user asks for it.
- **WJ-8. No catalog imbalance values.** The catalog's wheel data sheets
  give no imbalance. Rationale: the app guesses no number; the factory
  values of the Honeywell models have their source, and Basilisk marks
  its BCT and NanoAvionics values as estimates, which the source text
  says.

## The 3D model editor as workspace pages (MWS-1 to MWS-7, 2026-12-19)

Slice M-2 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.5 and §7). The
owner chose "All five, Budgets folded in" on 2026-12-19. No file format,
no simulation result and no existing workflow changes.

- **MWS-1: the pages embed the window's editor, not a copy of its
  parts.** `ModelEditorDialog.embed` takes away the window frame;
  `model_editor_dialog.shown_in(host)` sends an editor that shows into the
  host page. The spacecraft list still opens, applies, renames and closes
  every editor (`open_model_editor`). **Why:** one editor per spacecraft
  wherever it shows, and the file of the spacecraft list (owned by
  another slice) stays as it is.
- **MWS-2: the pages keep the editor's copy and its explicit apply.**
  OK is **Apply to** *spacecraft* and Cancel is **Discard changes**; both
  emit `accepted` and `finished` as before, so the owner applies the
  model as it did. After either, the page opens a fresh editor of the
  scenario's model. **Why:** live edits into the scenario would change
  what OK means in the window, and need changes in the spacecraft list.
- **MWS-3: an editor open in a window is not moved by itself.** The page
  says so and offers **Move it here**; **Open in own window** goes the
  other way. **Why:** the user opened the window; the app does not take
  it away without a click.
- **MWS-4: Parts is a page; each bottom tab is a page of its own, named
  as the tab** (`TAB_TITLES`). On Parts the tabs give their height to the
  parts, the form and the view; on a tab's page the tab shows under the
  view, without its tab bar. **Why:** the review lists them as pages;
  the view stays in sight while a pose, a mount or a measurement changes.
- **MWS-5: embedded, the editor's own shortcuts are off, and it takes the
  same keys only while the focus is in it** (a `ShortcutOverride` on the
  editor). **Why:** Ctrl+Z, Ctrl+Y and Ctrl+N are the main window's too,
  and a key bound twice fires neither. Esc and Enter do not discard or
  apply on a page.
- **MWS-6: Apply is not in the accent, and the page has no default
  button.** **Why:** the top bar's Run is the one accent of a view (UI
  audit UI-03), and Enter in a field must not apply the model.
- **MWS-7: the area joins the rail through the workspace kit
  (`MainWindow.add_workspace_area("model", ...)`, slice W0-2) at the end
  of `_fill_areas`**: its place after Budgets, its label "Model", its
  title "Spacecraft model", Go › Go to Spacecraft model with Ctrl+Shift+1
  and the empty state while no scenario is open all come from the kit's
  rail table. An editor on the pages whose spacecraft is removed is
  discarded: its model has nowhere to go. **Why:** one table owns the
  rail; the slice adds only its content.

## Workspace kit and rail order (WSK-1 to WSK-6, 2026-12-19)

Slice W0-2 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.0 and §6). The
owner chose "All five, Budgets folded in" on 2026-12-19, which approves
D-2 (one rail area per workspace, 15 areas), D-3 and D-4.

- **WSK-1: one table of the rail's areas, `gui.shell.RAIL_AREAS`.** Each
  entry has the area's id, icon, rail label, shortcut, full name and
  palette words. The window, the Go menu and the tests read it.
  **Why:** the order lived in `MainWindow._AREAS`, the palette words in a
  second dict and the Go menu in a third list; one table keeps them in
  step.
- **WSK-2: Ctrl+1 to Ctrl+9 keep their areas; the five subject
  workspaces take Ctrl+Shift+1 (Spacecraft model) to Ctrl+Shift+5
  (Comms), in rail order.** So Timeline (Ctrl+6) and Exports (Ctrl+7)
  sit below Thermal (Ctrl+8) and Software (Ctrl+9). **Why:** people
  have learned the keys; slice X-1 decides Ctrl+5 when Budgets goes.
- **WSK-3: a subject workspace joins the rail when its slice builds it
  (`RailSlot.later`, `MainWindow.add_workspace_area`).** Its Go command
  goes into its place in the Go menu then (`menu_bar.place_command`).
  **Why:** no empty area on the rail meanwhile, and each wave 2 slice
  adds one line to `main_window.py` instead of editing a shared list
  that five threads change at once.
- **WSK-4: short rail labels, full names in the header, the tooltip and
  the Go command** ("Model" and "Spacecraft model", "Comms" and
  "Communications"). **Why:** the rail is as wide as its longest
  label, and "Spacecraft model" would make it wider for every area.
- **WSK-5: the kit (`gui/workspace_kit.py`) is the Thermal area's parts,
  taken out of it; Thermal now uses them.** Overview table, spacecraft
  picker, borrowed form section, the Plots view with a group filter
  (`share_plots`, `PlotCatalog.set_groups`), the Timeline of some event
  kinds (`EventTimelineWidget(kinds=...)`). **Why:** one implementation
  that the Thermal tests already cover; the five workspaces add pages,
  not copies. The icons rotate-3d, zap and satellite-dish are bundled
  now for Attitude, Power and Comms.
- **WSK-6: every workspace list is flush with the area's edge, its pages
  at the page inset (`Workspace.inset_pages`), and its rows laid out
  again when it shows or the style changes (WK-14).** A row above the
  pages (`Workspace.add_header`) holds the thermal workflow strip or a
  workspace's spacecraft picker. **Why:** the lists were filled before
  the style sheet reached them, so their rows kept the bare font's
  16 px; and the Scenario tree, the model for the lists, is flush.

## PDF editions: no break points in fixed-width tables (PDF-30, 2026-12-19)

The 2.30.0 release pull request found the SUITP edition at 10,073 KiB
after compression, over the limit of decision PDF-20 (10,000 KiB, the
repository's `check-added-large-files` hook). It has 5439 test cases.

- **Decision PDF-30: a code span in a table with fixed column widths
  (`COLUMN_WIDTHS`) gets no `<wbr>` break points.** Such a table already
  lets its code break anywhere (`table.fixed code`), so the break points
  only chose where. Each break point split the span into its own tagged
  piece: about 76,000 `NonStruct` elements of the SUITP's 115,000. Without
  them the SUITP is about 9,050 KiB instead of 10,073 KiB, and it stays
  tagged. Tables that the browser sizes keep the break points, as they
  need them to size their columns. **Why:** the smallest change that
  keeps the tags (PDF-20) and the content. The other choices were worse:
  a higher limit changes the hook, a file outside `SpaceMissionStudio/`;
  a split SUITP changes the number of PDFs that the release check and
  the installers count (PDF-26, PDF-29). The SUITP grows by about
  200 KiB a release, so a split may still be needed in some releases.

## Comms workspace (CW-1 to CW-6, 2026-12-19)

Slice C-1 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.3 and §7). The
owner chose "All five, Budgets folded in" on 2026-12-19. No file format
and no result changes.

- **CW-1: Ground stations and Links are borrowed, not copied
  (`comms_workspace.BorrowedScenarioPage`).** The content of the Scenario
  tree's page moves into the Comms page while the Comms area shows
  (`QScrollArea.takeWidget`/`setWidget`) and goes back when another area
  shows. **Why:** one editor, so Undo, the Problems panel and the field
  paths work as in the Scenario area; the Scenario page is empty only
  while no one can see it.
- **CW-2: a station's Edit (and Add) on Comms › Ground stations shows
  the Scenario area at the station's form.** **Why:** a station's form is
  a node of the Scenario tree; borrowing every station node too is work
  for slice C-2.
- **CW-3: the Overview's state words are Downlink and data, Downlink,
  Data, no downlink (caution icon: the memory only fills), Links only,
  No radio.** The figures come from the scenario only: the run's margins,
  passes and data come with slice C-3. **Why:** the scenario is all the
  workspace can read before C-3, and "Data, no downlink" is the mistake
  WK-01 describes (a setting that is off, and nothing says so).
- **CW-4: Tools › Link budget at a geometry... and What if... open the
  page Comms › Link budget; the window is gone.** The review lists the
  page as "the Tools window as a page". **Why:** one place for the
  budget; the command, its keywords and the What if... button stay, so no
  path that people use is lost.
- **CW-5: the area reads the scenario only while it shows** (when it
  shows, and 250 ms after `ScenarioEditorWidget.problems_changed` while
  it shows). **Why:** no cost for an area no one looks at, and no line in
  the window's per-keystroke refresh that the other wave 2 slices also
  edit.
- **CW-6: the wiring is in `gui/main_window_comms.py`
  (`add_comms_area`), called once at the end of `_fill_areas`.** The
  breadcrumbs read any workspace's list (`Workspace.current_path`).
  **Why:** the four wave 2 slices change `main_window.py` at the same
  time; one call each keeps their merges small.

## Attitude area (AW-1 to AW-6, 2026-12-19)

Slice A-1 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`). The owner chose
"All five, Budgets folded in" on 2026-12-19, which approves the pages
that move. No file format, command line or result changes.

- **AW-1: the pointing budget page moves; it does not show in two
  places.** Budgets › Pointing is gone and Attitude › Pointing budget is
  the same `PointingPage` with a spacecraft picker above it. **Why:** the
  review folds Budgets into the workspaces (D-4); one place is easier to
  find than two, and X-1 removes the rest of the Budgets area later.
- **AW-2: the command ids stay `budgets.pointing.*`; their area and
  palette group become Attitude.** **Why:** the ids are in saved keyboard
  settings and in the docs; only where the commands lead changes.
- **AW-3: the Overview's button opens the pointing budget in the area; a
  second button, Edit attitude control, opens the scenario form's
  attitude control.** **Why:** the area has no form section of its own
  until slice A-2 borrows it; until then the Scenario area is where the
  guidance mode and gains are edited. In Orbit only the second button is
  off and says why.
- **AW-4: the Overview's pointing budget column has the badge's words**
  ("All met", "Not met: N", "TBD values", "No
  requirement", "None"), with the status icon. **Why:** one vocabulary
  for one status.
- **AW-5: the pages fill from the scenario only while the area is shown**
  (as the Budgets area, B-23). **Why:** the Overview computes each
  spacecraft's pointing budget; an edit elsewhere should cost nothing.
- **AW-6: Control margins move from Software to Attitude** (they came
  with PR 515 as Software › Control margins, ACT-8; this changes ACT-8).
  The page itself is unchanged; it reads the scenario as the other
  Attitude pages do, and Close still cancels and waits for its test.
  **Why:** the gains and the margins are attitude control work, the
  subject of this area (WK-02); Software keeps the flight software
  projects and the SIL runs. The Overview has no gains columns: the
  Control margins page shows the read-out per axis.

## Every push to develop runs the full tests (CI-7, 2026-12-19)

- **Decision CI-7: the `changes` job of `spacemissionstudio.yml` skips
  the tests for a docs-only change on a pull request only. A push to
  `develop` always takes the full path (test shards, quality, Windows
  platforms).** The push's previous commit stays the base of the
  `pre-commit` job. `tests/test_workflow_changes.py` runs the job's
  bash step in a small repository for each event. **Why:** a push was
  classified by its diff against the previous push, and that commit may
  never have been tested. The release check takes any successful run on
  the head of `develop`, so a docs-only run could also clear a release.
- **The case.** On 2026-12-19 #520 merged (c56a207). The docs-only
  records PR #528 merged minutes later (622de83). Its run cancelled the
  run of c56a207 (concurrency) and then skipped every test shard. So
  `develop` showed green with #520 untested.
- **Rejected: develop runs that do not cancel each other.** GitHub
  still cancels a waiting run when a third run arrives. A failed run
  followed by a docs-only merge also still shows green.
- **Rejected: a diff against the last tested `develop` commit.** It
  needs the Actions API and `actions: read` in the calling release
  workflow. It also needs a fallback for API errors.
- **The cost is small.** From 2026-12-12 to 2026-12-19, 3 of the 61
  pushes to `develop` that touched SpaceMissionStudio were docs-only.
  Pull requests keep the docs-only path.

## Attitude gains from bandwidth and damping (GD-1 to GD-6, 2026-12-19)

42 review I42-02 step 2. The owner answered "yes but fully implement
please" (2026-12-19) to a helper that fills K and P without a format
change; the full version keeps the design in the file too, so schema
version 15.

- **GD-1: a spacecraft's optional `control_design` (`natural_frequency_hz`,
  `damping_ratio`, `inertia_axis`) keeps the design; `control_params` K
  and P stay what the run applies, and a file with a design must hold
  both.** Written only when set; the step 14 to 15 only sets the version.
  **Why:** the owner asked for the full version, so the file remembers
  what was typed; K and P authoritative means no existing result moves
  and a design never changes a run without new gains in the file.
- **GD-2: K = 4 I w_n² and P = 2 ζ I w_n, the exact inverse of the
  read-out (`engine.control_gains.gains_for`), to six significant
  figures.** **Why:** one loop model for both directions; six figures
  keep the files readable and the read-out within 1e-5 of the design.
- **GD-3: one moment of inertia to design on, the largest by default
  (or the mean or the smallest of the hub's diagonal).** **Why:** K and P
  are scalars; on the largest moment every axis gets at least the
  bandwidth and the damping asked for, since a smaller moment gives a
  faster and better damped axis. The mean matches how the reference
  gains are scaled.
- **GD-4: the design uses the hub's moments, as the page's read-out does,
  not the flight software's inertia with the solar arrays.** Control
  margins notes the difference for a spacecraft with arrays. **Why:** the
  form edits the hub's moments; the arrays are on another page and built
  lazily, and the design must not change when an unrelated section is
  built.
- **GD-5: on the page, K and P follow the design and the inertia while the
  design is on, and cannot be typed. A design opened with gains that no
  longer match it keeps the stored gains until Apply design or an edit of
  the design.** Turning the design on starts it from what the gains in
  force give (to four figures). **Why:** opening and saving a form must
  never change a run unasked; starting from the gains in force means
  turning the design on changes nothing by itself.
- **GD-6: gains that differ from the design by more than 1 part in 10,000
  are a plausibility warning (`attitude.design_stale`), not an error.**
  **Why:** the inertia can change elsewhere (the 3D model); refusing the
  file would block work, and the run is well defined by K and P.

## The Spacecraft model area's Overview, budgets and checks (MDL-1 to MDL-6, 2026-12-19)

Slice M-1 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.5 and §7). The
owner chose "All five, Budgets folded in" on 2026-12-19, which approves
the pages that move. No file format, command line or simulation result
changes.

- **MDL-1: the Equipment and Mass pages move; they do not show in two
  places.** Budgets › Equipment and Budgets › Mass are gone; Spacecraft
  model › Equipment list and Mass budget are the same `EquipmentPage` and
  `MassPage`, each under a spacecraft picker. The Budgets area keeps
  Power, Pointing and Propellant until their slices move them and X-1
  removes it. **Why:** the review folds Budgets into the workspaces
  (D-4), as the Pointing page did (AW-1); one place is easier to find
  than two.
- **MDL-2: Design Checks moves from Run to Spacecraft model › Design
  checks.** The Run area keeps Run, End of Life, Plan, Thermal, Pipeline,
  History and Log. `analyses.design_checks` keeps its id and its menu
  place and now leads to the new page. **Why:** WK-11 and WK-12: the
  checks are of the 3D model, and Run is about running.
- **MDL-3: the command ids stay.** `budgets.add_item` and
  `budgets.remove_item` keep their ids, keys (`Ctrl+Shift+N`, `Ctrl+Del`),
  menu (Tools › Budgets) and palette group, and their area is the
  Spacecraft model now. `budgets.copy_csv` (`Ctrl+Shift+C`) copies the
  Equipment list or Mass budget page while one is shown in the Spacecraft
  model area, and the Budgets page shown otherwise. A Problems entry or a
  trace of a `budgets.*` field (not a pointing one) opens Spacecraft
  model › Equipment list of its spacecraft. **Why:** the ids are in saved
  keyboard settings and in the docs; only where the commands lead
  changes.
- **MDL-4: the Overview computes nothing new.** Its row per spacecraft has
  the model's state ("Modelled", "No model", "Model problems"), the parts,
  the mass and centre of mass the model gives (`model3d.derive`), the
  facets, whether the spacecraft's values match the model
  (`model3d.stale_fields`: "Match", "Differ: ...", "Not applied") and the
  launcher check (`analyses.launcher.launcher_check`: "Fits",
  "Outside: N parts", "Over limits: N", "No launcher"). A status is a
  word with an icon, never a colour alone. **Why:** the same functions as
  the Problems panel's `model.stale` and `design.envelope_protrusion`
  checks and the Design checks page, so the numbers agree.
- **MDL-5: the pages fill from the scenario only while they are shown**
  (as the Budgets area, B-23), and the Overview reads mesh files through
  one `model3d.MeshCache` of its own. **Why:** deriving a mesh model and
  checking the launcher can take a while; an edit elsewhere should cost
  nothing.
- **MDL-6: the spacecraft picked on one page of the area is picked on the
  others** (Overview, Parts and the editor's pages, Equipment list, Mass
  budget). Design checks keeps its own list, because changing it there
  would drop the report shown. **Why:** the pages are one subject; moving
  between them should not change the spacecraft.

## Orbit workspace (ORB-1 to ORB-5, 2026-12-19)

Slice O-1 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.4 and §7). The
owner chose "All five, Budgets folded in" on 2026-12-19.

- **ORB-1: the Overview computes no lifetime and no budget; it shows the
  latest estimate of Run › End of Life and of Budgets › Propellant
  (Compute budget) for a spacecraft while it is current, else "Not
  estimated" and "Not computed" with the page that makes it.** New
  read-outs `LifetimeWidget.current_lifetime(name)` and
  `BudgetWidget.current_delta_v(name)` give them; "current" is the
  pages' own staleness test (HF-02). **Why:** a lifetime or a budget
  takes up to minutes and depends on the choices on its page; a table
  must not freeze the window or show a figure made with choices nobody
  sees. A launch-delay sweep or an altitude trade leaves the Overview
  without a delta-V: the budget its table shows is not the nominal one.
- **ORB-2: a, e and i of a Cartesian state or a TLE are the osculating
  elements at the scenario epoch; the period is 2π √(a³/μ) with the
  central body's μ from Basilisk (a small body's from
  `engine.small_bodies`); a libration-point orbit shows its name and its
  three-body period, without elements.** **Why:** the same state the run
  starts from; a halo orbit has no Keplerian elements about one body.
- **ORB-3: the table fills while the Overview shows, not on every edit
  made elsewhere.** **Why:** the TLE propagation and a new halo
  orbit's correction cost time; nobody sees the table meanwhile.
- **ORB-4: the generator buttons press the Scenario area's own buttons;
  their dialogs open over the Orbit area, which stays shown.** The
  phasing and ROE buttons are off, with the reason, while the scenario
  has no spacecraft (a formation follows one). **Why:** one code path
  for the three generators (Undo, the toast, the value marks); the
  Tools › Scenario commands still go to Scenario › Spacecraft as before.
- **ORB-5: the area is built by `orbit_workspace.install_orbit_area`,
  called once at the end of `MainWindow._fill_areas`.** Its links hold
  the window weakly. **Why:** wave 2 adds
  five workspaces in parallel; a short hook in `main_window.py` keeps
  their changes apart, and a closure over the window would keep a
  dropped window alive (`test_menu_bar`).

## Power workspace (PWR-1 to PWR-6, 2026-12-19)

Slice P-1 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.2 and §7). The
owner chose "All five, Budgets folded in" on 2026-12-19. The area is
built from the workspace kit (`gui/workspace_kit.py`, decisions WSK-1 to
WSK-6).

- **PWR-1: Power budget shows the Budgets › Power page itself, shared
  (`gui.shared_tab.SharedTab`), not moved out of the Budgets area.** The
  page moves to the area that shows it, as the thermal page does between
  Run, Results and Thermal. Back in Budgets, that area fills it for its
  own spacecraft again. **Why:** one widget and one computation. The
  Budgets area stays whole until slice X-1 removes it, with its tests
  and documents, in one step. The sibling slices that move Pointing,
  Equipment and Mass do not edit the same lines of `budgets_area.py`.
- **PWR-2: Power modes is read only.** It lists the power side of the
  equipment list (each powered item's power modes and the system modes
  that use each one); **Edit equipment list** opens Budgets › Equipment.
  **Why:** one editor of the equipment list; slice M-1 moves that editor
  to the Spacecraft model area.
- **PWR-3: the Overview computes nothing new.** Its figures are the
  spacecraft's own fields, `analyses.power_budget` (Power budget's bold
  duty-cycle average row) and the last run's recorded series. The lowest
  charge is a percentage of the battery capacity of the spacecraft as
  run. The eclipse share counts each sample in shade (illumination factor
  below 1) from midway after the sample before it. It counts to midway
  before the next sample, the rule of the eclipses in `engine.events`. **Why:** the same numbers
  as Results › Overview and Power budget, with no second model.
- **PWR-4: while the Power page is in the Power area, its Copy as CSV is
  the area's own (no shortcut); the Budgets area's Copy button is hidden
  there.** `PowerPage.copy_button` names that button. **Why:** the
  Budgets area's Copy copies the page that area shows and shows the area
  first, so in the Power area it jumped away. `Ctrl+Shift+C` stays the
  Budgets command it is.
- **PWR-5: Edit power system opens the spacecraft's power fields in the
  Scenario area** (`ScenarioEditorWidget.show_field` with the path
  `power`). **Why:** slice P-2 borrows the Power section into the area
  once W0-1 has cut it out of "Power / propulsion / link budget"; until
  then the fields are only there.
- **PWR-6: the window side is in `gui/main_window_power.py`**
  (`build_power_area`, `add_power_area`). The breadcrumbs name the page
  of any workspace area (`Workspace.current_path`), not only of Thermal
  and Software. **Why:** `main_window.py` gains four short lines,
  next to the ones the other wave 2 slices add, and no branch per area.
  The pages fill only while the area shows (decision B-23).

## The spacecraft form cut by subject (workspaces review W0-1, 2026-12-19)

Burki approved the cut with the workspaces review's card ("All five,
Budgets folded in", decision D-3). The sections and their groups are the
review's table (`reviews/workspaces-2026-12.md` §5.0).

- **SF-1. One build step per section, in an order of their own.** The
  sections are built Orbit, Mass and drag, Sensors and actuators,
  Attitude, Navigation, Power, Communications, Orbit control and
  propulsion, 3D model, Thermal model; the tabs show the review's order.
  Showing a section builds the ones before it in the build order.
  Rationale: Attitude reads the inertia (Mass and drag) and the wheels
  (Sensors and actuators), and each page stays complete when it is built,
  so `section_built` still comes once per page.
- **SF-2. Comms pointing refreshes the Attitude hint.** It is built after
  Attitude; until then the hint takes it as off, and it refreshes the
  hint when it is built and when it is ticked. The hint now names
  "Comms pointing (Communications section)". Rationale: comms pointing
  is a subject of Communications in the review, and the hint keeps the
  link to the FSW mode it replaces.
- **SF-3. Name stays on Orbit, the first section.** Dry mass goes to Mass
  and drag. Rationale: the page opens on Orbit, and a problem with the
  name opens the first section as before.
- **SF-4. Orbit only hides comms pointing and the navigation errors.**
  They were on the hidden Attitude control section; their sections are
  shown in Orbit only now, so the groups are hidden (and stay off) there.
  Power shows "Power needs the attitude" with **Switch to Full attitude**,
  as Thermal model does (TH-03). Rationale: no section is a blank page,
  and nothing that Orbit only cannot run becomes visible.
- **SF-5. Magnetic momentum management goes with momentum dumping to
  Attitude.** The review's table names only momentum dumping; the two are
  the alternatives for unloading the wheels. The gravity-gradient tick
  stays in the inertia group (Mass and drag). Rationale: one place for
  wheel unloading; the inertia group is where the torque's input is.
- **SF-6. The places in texts follow the sections.** Tooltips, messages,
  the flight-software export's TRACEABILITY.md, the bundled templates'
  descriptions (07, 23, 26, 27) and the user manual name the new
  sections. `tests/test_place_names.py` now also rejects the old section
  names. The golden files do not change (the descriptions are not in
  them).
- **SF-7. The spacecraft dialog is at most 90 % of the screen wide.** Ten
  tabs make the tab bar about 1020 px; past that width the bar scrolls.
  Rationale: the dialog still opens with every tab label in view on a
  1280 px screen, and never wider than the screen.
- **SF-8. The form grid counts a widget in the label column that is no
  label.** The orbit's anomaly choice (a drop-down in the label column)
  is wider than the Orbit page's labels; the grid could not widen it, so
  Name and the orbit's fields started at two x
  (`test_form_grid::test_the_fields_of_a_page_start_at_one_x`). On the
  old "Orbit / mass" page a longer label hid this. Rationale: the column
  must hold what is in it; the fix is in `FormGrid.column_x`.
- **SF-9. Five thermal help labels are cut to 160 characters.** With
  Thermal model as the last section, `test_label_text` walks the thermal
  editor's tabs while they are shown and found five help labels of 187 to
  302 characters (Faces, Cases, Solver margins and ray tracing, Mesh).
  They are shorter now, the longest notes as two or three lines of their
  own. Rationale: the design rule the test keeps (no cramped help
  paragraphs); the words keep their meaning.
- **SF-10. The saved-text and scenario hashes of templates 07, 23, 26
  and 27 are recorded again** (`tests/data/scenario_hashes.json`, 8
  values). Only their descriptions changed (SF-6); the description is a
  part of the saved text and of the scenario hash. No golden file holds
  the hash. Rationale: as for template 32's description in PR 513.
- **SF-11. The Orbit control and propulsion builder is split in three**
  (`_build_propulsion_section`, `_build_keeping_groups`,
  `_build_formation_groups`), so it stays under the complexity limit
  C-7 (15). The Power builder's old baseline entry (18) is gone: it now
  scores 2. Rationale: C-7 counts the whole builder; the split keeps the
  group order on the page.
- **SF-12. Orbit › Edit orbit opens the form's "Orbit" section by its
  name** (`orbit_workspace.OrbitWorkspace.open_orbit`), no longer the
  first section whose name starts with "Orbit", which PR 520 used while
  the section was still "Orbit / mass". Rationale: "Orbit control and
  propulsion" also starts with "Orbit".

## 3D view tools and new part masses (S4-9 to S4-15, 2026-12-20)

The rest of the model editor review's slice S4 and the open part of
ME-14 (backlog package P9). No scenario field, no engine change, no
schema step.

- **S4-9 New parts start at 0 kg.** The review's fix was "start new
  parts at 0 kg with a needs-a-mass marker, or ask". Asking adds a
  dialog to every Add; the marker is quieter and the 0 kg note on the
  form already existed (MR, S7). The row of a part that counts toward
  the mass with 0 kg ends in "needs a mass". Two tests that read the old
  default masses now set those masses (80 kg and 6 kg) before they
  check the same totals (test changes of the same name).
- **S4-10 A second menu, Tools.** The Display menu keeps its three
  switches (a test names them). Labels, grid, section, handles and
  Larger view go in a Tools menu beside it, so the bar keeps its width
  at the editor's smallest size. The keys L, G, H and M work, as 1 to 7
  and F do, only while the view has the focus.
- **S4-11 The grid is the body x-y plane through B.** That is the plane
  the positions are measured from. The spacing is 1, 2 or 5 times a
  power of ten, about ten lines across the model, and its value is
  written at a corner. It is no snap grid: the handles move by their own
  step.
- **S4-12 The section is a view of the meshes only.**
  `model3d/section.py` cuts each shown part's triangles at the plane and
  keeps one side, in the same winding; the cut is outlined, not capped.
  The plane starts at the middle of the model along its axis. Facets,
  mass properties and results always use the full meshes.
- **S4-13 Handles are clickable markers, not drags.** Plotly's 3D scene
  has no drag of a trace, so the move handles are cones on the six sides
  of the selected part's box and the turn handles are a ring about each
  body axis with a + and a − marker. A click moves or turns the part by
  a step set under the bar (0.05 m and 15 deg at first) in the body
  frame, through the S5 placement helpers, so a part in a group moves
  along the body axes too. Each click is one undo step.
- **S4-14 No handles on the stowed model.** They change the deployed
  placement; while the Stowed tab shows the stowed model they are not
  drawn. The thermal views, which share the widget, get labels, grid and
  section but no handles and no Larger view.
- **S4-15 Larger view hides the parts list, the form and the bottom
  tabs** and gives them back; the tabs stay hidden when the Spacecraft
  model area asked for that (its Parts page). The default share of the
  view grows from 570 to 610 of 1,280 px; the form keeps its 460 px
  minimum and scrolls.

## Monte Carlo "Later" items MC-L1 to MC-L3 (2026-12-20)

The three Monte Carlo items of `BACKLOG.md` "Later". The work ran under
the owner's standing permission (2026-12-13). The scenario file and the
batch summary do not change. The golden files are byte-identical.

- **Decision MC-54: an orbit batch has envelopes of its altitude and
  offsets.**
  - `to_result_set` adds `<sc>.monte_carlo.altitude_envelope` and
    `<sc>.monte_carlo.<radial|along_track|cross_track>_offset_envelope`:
    `percentile_envelope` over every run, by the batch's percentiles and
    method. **Why:** the same function and model as the thermal and
    operations envelopes (MC-50), so a P95 means the same on every page.
  - Every run, not only the first `MAX_PLOTTED_RUNS`. **Why:** the
    plotted runs are a display limit; a percentile of a part of the runs
    would be another number.
  - The Plots tab features the along-track and altitude envelopes. The
    spread (1-sigma) stays the first plot. **Why:** a user who reads the
    spread keeps it; the envelope adds what it cannot say.
- **Decision MC-55: Add cases... in the window runs `add_cases` in a
  child process.**
  - Results › Monte Carlo has **Add cases...**. It asks for the number
    of cases (a number dialog; the default is the most that a
    requirement with an allowed probability still needs,
    `runs_to_show` minus the runs evaluated, else as many cases as the
    batch has). The main window runs `engine.monte_carlo.add_cases` in
    a spawned child (`gui.monte_carlo_process.run_addition`), as a batch
    runs. **Why:** Basilisk's Controller needs a main thread (as for a
    batch); the dialog is one number, and the default is the number a
    user needs to choose.
  - `monte_carlo_case.add_cases_refusal` checks first, on the GUI
    thread, without Basilisk: the batch's scenario hash, random
    sampling, an orbit batch with its summary, and the case limit. The
    refusal is a row of the Problems panel, as a refused case's.
    `add_cases` checks again. **Why:** a refusal before anything runs
    leaves the views as they are; the engine stays the backstop.
  - The progress counts the files in `.adding-cases`. Cancel ends the
    child and its processes and deletes `.adding-cases`; the batch stays
    as it was. **Why:** `add_cases` changes the batch only after every
    added case ran and was read (MC-53), so there is nothing to keep.
  - Run this case takes the batch's number of cases from its
    provenance (`monte_carlo_settings.num_runs`), not from the scenario.
    **Why:** an added case is a case of the batch, and adding cases does
    not change the scenario (its hash must stay the batch's).
  - Only an orbit batch of random draws. **Why:** `add_cases` refuses
    the others (MC-51, MC-53).
- **Decision MC-56: the Requirements tab plots a requirement's
  convergence.**
  - Picking a requirement plots `requirement_convergence`: the
    estimate k/N and the upper bound after each case, in case order,
    as step lines, and the allowed probability as a dashed line. The
    subtitle gives `runs_to_show` and the runs evaluated now. **Why:**
    the command line's convergence table (MC-49) in the window; the last
    point is the table's row.
  - The first requirement is picked only when the tab is shown. **Why:**
    a plot's web view costs a Chromium renderer.
- **Decision MC-57: a custom outcome's series is picked from what the
  spacecraft records.**
  - The Series field is an editable list of
    `engine.series_names.expected_series_names` for the spacecraft
    picked, by their names after `"<spacecraft>."`. It follows a change
    of spacecraft. **Why:** the same prediction as the Report step's
    list; a Basilisk test compares it with real runs of every template.
    This replaces the reason of MC-48 for a typed name.
  - A typed name stays allowed; a note under the field says when the
    prediction does not list it. **Why:** the prediction can miss a
    series that a plug-in adds; a run without the series gives no value,
    as before (MC-48).

## Orbit workspace, wave 3 (ORB-6 to ORB-10, 2026-12-20)

Slices O-2, O-3 and O-4 of the workspaces review
(`/mnt/project-files/reviews/workspaces-2026-12.md`, §5.4 and §7),
which the owner approved on 2026-12-19 ("All five, Budgets folded in").
They are the first wave 3 slices, so they also add the kit parts that
the other workspaces' wave 3 slices use.

- **ORB-6: End of Life and the propellant budget move; they are not
  shared.** `MainWindow.lifetime_scroll` and `budget_scroll` are pages
  of the Orbit list only; Run loses its End of Life tab and Budgets its
  Propellant tab. Command ids (`analyses.end_of_life`,
  `analyses.budget`), the page widgets and their exports stay; their
  area is "orbit". **Why:** the review's slice table ("pages move"), as
  A-1 moved the pointing budget; one place per page. The engine's
  provenance texts that say "the End of Life page" stay, so no record
  or result changes.
- **ORB-7: a borrowed section is the spacecraft form's own section,
  through `workspace_kit.SectionBorrower` and
  `ScenarioEditorWidget.section_form(name, section)`.** The page shown
  binds right after it shows; any other area gives every section back
  (`on_area_changed`); a new pick on one page picks it on every page
  and gives the old spacecraft's sections back at once; a form built
  again (Undo) binds again while its page shows. `thermal_form` is now
  `section_form(name, "Thermal model")`. **Why:** one editor per field
  (Undo, Problems, the Inspector), as the Thermal area's Model page
  (TC-07); one borrower for the five workspaces instead of five copies
  of the thermal code.
- **ORB-8: the workspaces' Results pages share the one Results Plots
  view.** `MainWindow.plots_share` (`share_plots` with no page at
  first) and `add_plots_page` give it a place on each Results page;
  `SharedTab.add_place` adds a place after the sharing began.
  `show_view(results_widget)` brings the view home first, so a "show
  the plots" from a run or a link always means Results › Plots.
  **Why:** no new plotting code (§2 of the review), one plot state; a
  workspace built later than the window's Results tabs still joins.
- **ORB-9: a workspace's Events page follows the Timeline area's run
  (`EventsPage.follow`, `EventTimelineWidget.shown_run`), read when the
  page shows.** **Why:** no run hook per workspace in
  `main_window_run.py`, and nothing is computed for a page nobody opens.
- **ORB-10: Edit orbit opens Orbit › Orbit, not the Scenario area.**
  **Why:** the borrowed section is the same editor; staying in the area
  keeps the work in one place, as Thermal's Edit thermal model does.

## Plot views in other frames (PF-1 to PF-6, 2026-12-20)

Backlog slices TR-R4-17 (ECEF), TR-R4-18 (RTN/LVLH) and TR-R4-19 (the
frame choice on the plots), in one pull request. No schema step, no
change to a run or a golden file.

- **PF-1 Own module `engine/plot_frames.py`.** The backlog named
  `engine/frames.py`. The Earth's orientation comes from
  `operations.geometry`, which imports the engine; in `engine/frames.py`
  that made a new import cycle (`tests/test_import_layers.py`). Nothing
  in the engine imports the new module, only the GUI.
- **PF-2 ECEF is the run's frame P.** The plot turns N into the frame
  the run used for the Earth, as `operations.geometry.earth_dcm`
  chooses it: ITRF93 (ERFA IAU 2006/2000A, UT1 as UTC, no polar motion)
  when the IERS files cover the run, else IAU_EARTH. The ITRS is built
  as `c2t06a` builds it, with the precession-nutation matrix taken hourly
  and interpolated: within 1e-10 of `c2t06a` (under 5 mm at the
  geostationary radius) and 0.12 s instead of 7 s for 259 200 samples
  (30 days at 10 s), so a plot redraw stays short. Other central bodies:
  no ECEF (the plot stays as recorded); their run records no orientation
  at the plot's samples.
- **PF-3 A velocity in ECEF is relative to P:** `[PN] v + [PN]' r`, the
  rate from a central difference of +-30 s (truncation and the round-off
  of the float time each under 1e-5 m/s at the geostationary radius). A
  delta-V is only turned.
- **PF-4 One orbit frame, RTN = the Hill frame H.** R radial out, N
  along r x v, T = N x R, as frame H of `engine.frames` and the RTN of
  manoeuvres. A separate LVLH with z to nadir is not offered: the same
  axes in another order would read as a different answer. A velocity in
  RTN is the inertial velocity in RTN components (radial and horizontal
  speed), not the velocity seen from the turning frame. The orbit frame
  is the spacecraft's own state at the same samples; burn series use the
  position and velocity at the burn. Stations and planets have none.
- **PF-5 Display only.** The run, the golden files, Export CSV, reports
  and the reproduction bundle stay in N. **Export all** writes the CSV
  of each shown plot as before and, for a plot in another frame, also
  the shown values (`<spacecraft>.position_ECEF.csv` and the like) with
  a `# frame:` line that names the frame and the recorded series. The
  readout shows the framed values; **Why this value?** is off for them
  (no recorded trace). A compared run is shown in the same frame, or not
  at all when the frame cannot be computed for it.
- **PF-6 A record without its central body** (1.3.1 and earlier, and
  hand-built results) counts as Earth-centred: every run of those
  versions was.

## Prince-Dormand 8(7) integrator for long orbit-only runs (LRI-1 to LRI-6, 2026-12-20)

Burki asked (2026-12-19) for an integrator that runs orbit-only
simulations of up to ten years in reasonable time, and picked a
high-order variable-step integrator such as Dormand-Prince 8(7) or a
multistep method. Mean-element propagation was not picked. Splitting
the attitude from the orbit was rejected and is not built.

- **LRI-1 Prince-Dormand 8(7) on Basilisk's generic class.** Basilisk
  2.12 ships `svIntegratorAdaptiveRungeKutta` (here with 13 stages),
  which takes any embedded Butcher table. The app gives it the RK8(7)13M
  table of Prince and Dormand (J. Comput. Appl. Math. 7(1), 1981),
  checked against GMAT's `PrinceDormand78` (Apache-2.0; numbers only, no
  code used) and by its order conditions in exact arithmetic. No
  Basilisk code changes. Basilisk keeps the solution of its `b_star`
  weights, so `b` is the 7th-order and `b_star` the 8th-order set;
  swapped, a ten-day two-body test was 21 m off instead of 0.40 m. A
  multistep method was not taken: Basilisk has none, and one would mean
  new C++ in Basilisk. Why not RKF78 alone: its error estimate belongs
  to the 7th-order solution; at relative tolerance 1e-12 and a 600 s
  step it was 20 m off Kepler in ten days where Prince-Dormand was
  0.40 m, in the same time.
- **LRI-2 Mid-step environment, for dp87 only.** A long step moved the
  orbit through what Basilisk refreshes once per step, not through the
  integrator. (a) The gravity model's mid-step orientation was the
  linear extrapolation made orthonormal by one Newton step: 8.6 km in
  a two-body day at 1800 s, whatever the tolerance. dp87 turns the
  orientation exactly about its spin axis: within 0.5 m at 600 s and
  1800 s. (b) The eclipse and the air density come from the state at
  the start of the step and lag the orbit by half a step. The lag is a
  bias (the eclipse arc and the density pattern move along the orbit):
  in ten days, SRP alone moved the orbit 4.2 km at a 600 s step. dp87
  gives the eclipse model, the atmosphere's geodetic proxy and the wind
  model the state moved half a step forward on a Kepler orbit
  (`engine/mid_step.py`), and the proxy the mid-step orientation:
  426 m in the same ten days. rkf45 and rkf78 keep the old behaviour so
  that no existing result changes (the golden files are byte for byte
  the same). The same lag is in their results: rkf78 at 60 s was 334 m
  off a 10 s run in those ten days; changing that needs its own
  decision, because it moves every result.
- **LRI-3 Own tolerances, 1e-12.** `dynamics.prince_dormand_relative_tolerance`
  (1e-12) and `..._absolute_tolerance` (1e-8, Basilisk's default), so
  that tuning dp87 leaves rkf45 and rkf78 runs as they were. Ten
  two-body days at 600 s: 24 m off Kepler at 1e-10, 0.40 m at 1e-12,
  for about 1.5 times the work; in a perturbed run 1e-10 is about 12 %
  faster and no more accurate, as the step's remaining error dominates.
- **LRI-4 Orbit-only runs only.** The attitude controllers, sensors and
  flight software run once per dynamics step, so a long step would skip
  them; validation refuses dp87 when `simulation_mode` is not
  `orbit_only`.
- **LRI-5 Step: 300 s advised, flagged above 600 s.** Thirty days,
  700 km Sun-synchronous, degree 8, drag (95th percentile), SRP, Sun and
  Moon, against dp87 at 10 s: dp87 58 m off at 120 s, 479 m at 300 s,
  1.4 km at 600 s, 10.9 km at 900 s; rkf78 585 m at 10 s, 3.5 km at
  60 s. 300 s is closer than rkf78 at 10 s; 600 s is closer than rkf78
  at 60 s (today's limit `checks.long_step_s`). Above 600 s the
  tesseral terms' frozen orientation, eclipse edges inside a step and
  the Kepler shift grow fast. `checks.long_step_prince_dormand_s`
  = 600 s. Ten years of that orbit (four runs at once on 4 CPUs):
  13.5 min at 300 s, 9.0 min at 600 s, rkf78 at 60 s 29 min. Against
  dp87 at 60 s over the ten years (the semi-major axis decays 33.5 km):
  dp87 at 300 s was 4.4 km off along the orbit after one year and
  ended with the semi-major axis 0.2 km off; at 600 s 8.0 km and
  0.8 km; rkf78 at 60 s was already 499 km off after one year.
- **LRI-6 Scenario schema 16.** The integrator lives in the scenario's
  simulation settings, so the new value is a schema step, as steps 5 to
  15 were for their new options (Burki, decision card, 2026-12-20, which
  said 15; the gains-from-bandwidth step took 15 first, so this one is
  16). `_migrate_15_to_16` only sets the version; the templates change only
  on their `schema_version` line.

## Mid-step eclipse and density for rkf45 (2026-12-20)

- **MSE-4 rkf45 takes the mid-step environment.** Burki asked on
  2026-12-20 that no open item is left. The coordinator then asked for
  the rkf78 fix (MSE-1, MSE-2) to be given to rkf45 as well. rkf45 is
  now one of `service.MID_STEP_INTEGRATORS`. Its eclipse, atmosphere
  proxy and wind read the state moved half a step on, and its series
  take the half-step stamps. It keeps the one-step planet orientation,
  as rkf78 does.

  The test orbit is a 700 km Sun-synchronous orbit with degree-8
  gravity, drag, SRP, the Sun and the Moon. Ten days, against dp87 at
  10 s:

  | Step | Before | After |
  |---|---|---|
  | 10 s | 54.8 m | 1.2 m |
  | 30 s | 117.9 m | 286.2 m |
  | 60 s | 32.8 m | 304.6 m |

  The rise at 30 s and 60 s is not from the fix. It is rkf45's own
  error at the relative tolerance of 1e-10, which it shares with rkf78.
  At 1e-13, rkf45 was 0.7 m off at 30 s and 4.2 m at 60 s. The half-step
  lag pulled the other way, so the old values were small partly by
  chance. The tolerance stays as it is: changing it would move rkf78
  results too. For steps above 10 s, the docs advise rkf78.

  Euler and RK2 keep the start-of-step environment. Their error at any
  useful step is far larger than the lag.

## Mid-step eclipse and density for rkf78 (MSE-1, MSE-2, 2026-12-20)

The Prince-Dormand thread found that the eclipse model and the
atmosphere read the spacecraft state of the start of the step. That
state is half a step behind the orbit they act on (decision LRI-2). For
rkf78 the lag is a bias, as it was for dp87. Ten days of a 700 km
Sun-synchronous orbit at a 60 s step were 338 m from dp87 at 10 s.
Burki agreed (2026-12-20) that rkf78 results may move to fix it. No
Basilisk code changes.

- **MSE-1 rkf78 reads the environment at mid-step.** rkf78 now builds
  what dp87 builds (`engine/mid_step.py`). The eclipse model, the
  atmosphere's geodetic proxy and the wind model read the state moved
  half a step forward on a Kepler orbit. The proxy also reads the
  mid-step planet orientation. The same ten days at 60 s are then 0.5 m
  from the reference, and at 10 s 0.0 m (56 m before).

  rkf78 keeps the one-step planet orientation. Its error, about
  `(omega h / 2)^4`, is negligible at the steps rkf78 is checked for.
  rkf45, RK2 and Euler stay as they were, so their results do not move:
  Burki's yes named rkf78. The golden outputs of every rkf78 template
  are recorded again.
- **MSE-2 Mid-step series are stamped half a step earlier.** Some
  modules run before the spacecraft: the eclipse, the atmosphere and the
  panels. Their series were stamped one step before their step (SIM-06).
  That was the time of the state they read. With dp87 and rkf78 that
  state is half a step on. So the series are stamped half a step before
  their step.

  At t = 0 the mid-step state is the initial state, unmoved: no step
  integrates with it. So the first sample stays at 0, and an eclipse at
  the start still starts at 0. The panels' power takes the eclipse's stamp.
  Their Sun angle comes from the start-of-step attitude, which changes
  slowly. This also fixes dp87: since it was added, its series were
  stamped a full step early. At a 600 s step its eclipse edges were
  300 s early.
- **MSE-3 The mid-step model has no random seed.** Basilisk's Monte Carlo
  Controller draws a seed for every model that has `RNGSeed`. It does so
  before the dispersions, from the same generator. A seed for the
  mid-step model would move every dispersion of the rkf78 Monte Carlo
  templates, and with them their stated outcomes. The model draws no
  random numbers, so it has no `RNGSeed`. Every Monte Carlo draw stays
  as it was, and the provenance lists no seed for it.

## Reading the thermal plots (TPR-1 to TPR-6, 2026-12-20)

Thermal review TH-10 (Low): the thermal plots were static pictures. Two
array nodes had the same curve, there was no read-out, zoom, series
toggle or eclipse shading. Package P8 of the backlog inventory.

- **TPR-1 The view reads a frame; the plots stay SVG.** The plots stay
  the SVG pictures of T-31/T-40 (no plotting library, no web view).
  `thermal.plots.temperature_figure` and `heat_flow_figure` return the
  screen copy with a `Frame`: the plot area, the axis ranges, the legend
  entries and each line at full resolution. `SvgPlotView.set_frame`
  paints the cursor, the dots and the read-out over the picture. It asks
  the owner for a new picture to zoom or hide.
- **TPR-2 The exported files do not change.** `temperature_svg` and
  `heat_flow_svg` call the figure functions with their old defaults, so
  the 2.11.0 hashes of `test_thermal_plot_style.py` hold. Eclipse bands,
  zoom and hidden lines are screen options only.
- **TPR-3 Eclipse is the run's eclipse factor below 0.5.** Each
  `CaseResult` now keeps the pass's eclipse factor and orbit period
  (`sunlight`, `period_s`; not compared, not in any record). A case
  flown on its own pass (R6) keeps that pass's. Penumbra counts as
  eclipse past its midpoint. The band is the theme's secondary text
  colour, see-through, named "Eclipse" in the legend (never colour
  alone).
- **TPR-4 "Orbit phase" is an orbit count.** The review proposed orbit
  phase as an x axis option. **Time axis › Orbits** shows time over the
  orbit period (0 to N orbits). A peak's place in its orbit is the
  fraction, and the orbits stay apart. A phase folded to
  0..1 would draw the orbits on top of each other. It is off, with the
  reason, when the case does not know its period.
- **TPR-5 One zoom for both plots, reset per case.** A drag zooms the
  time span of the temperature and the heat-flow plots together. Another
  case clears the zoom, as a case flown on its own pass has its own
  times. Hidden lines are kept by name over cases.
- **TPR-6 Click to pick, not to cursor.** A click near a line (8 px) on
  the all-nodes temperature plot picks that node in the **Node** list:
  its ranges and heat flows show. The read-out has at most 12 rows (the
  highest values) and then "N more", so a 39-node model stays readable;
  `Ctrl+C` copies every row.
