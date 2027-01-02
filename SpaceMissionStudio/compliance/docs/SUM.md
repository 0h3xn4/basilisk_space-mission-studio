# SpaceMissionStudio: Software User Manual (SUM)

DRD: ECSS-E-ST-40C Annex H
Document: SMS-SUM, issue 1 (draft), 2026-10-08; menu and window names updated 2027-01-02; Python 3.14 only from 2026-10-27. Remediation R14.

**Status:** draft.
- The user documentation already exists:
  - `USER_MANUAL.md` (UM), the tutorial and reference for users;
  - `README.md` and `docs/reference/` (RM), features, verification status,
    limitations and data policy;
  - `docs/getting-started.md` (GS), installation, first run and the most
    common installation problems;
  - `docs/troubleshooting.md` (TS), error messages and their fixes;
  - `docs/user-manual/` (HT), task-oriented how-to pages, including the
    CLI (`command-line.md`);
  - `examples/` (EX), Python scripts using the tool as a library.
- This SUM maps each DRD section to them and adds what they do not cover:
  - data files;
  - security;
  - error messages;
  - recovery.
- Its fitness for users is for users to judge (H01).

## 1 Introduction (H.2.1<1>)

This SUM is the entry point to the user documentation of SpaceMissionStudio
2.40.0. Users should read the UM; this document points to it section by
section and holds the information ECSS-E-ST-40C asks for that the UM does
not.

## 2 Applicable and reference documents (H.2.1<2>)

| Ref. | Document |
|---|---|
| UM | `USER_MANUAL.md` |
| RM | `README.md`, `docs/reference/` |
| GS | `docs/getting-started.md` (`GETTING_STARTED.md` points to it) |
| TS | `docs/troubleshooting.md` |
| HT | `docs/user-manual/` |
| EX | `examples/README.md` and its scripts |
| AD1 | ICD (`ICD.md`, `ICD_cli.md`): file formats and CLI |
| AD2 | CSD (`CSD.md`): frames, time scales, units |
| AD3 | Security analysis (`security_analysis.md`) |
| AD4 | `packaging/README.md`: installers |

## 3 Terms, definitions and abbreviated terms (H.2.1<3>)

UM chapter 17 (glossary) and the SRS terms. This manual also uses these
abbreviated terms:

| Term | Meaning |
|---|---|
| EX | `examples/`, the Python scripts that use the tool as a library |
| GS | `docs/getting-started.md` |
| HT | `docs/user-manual/`, the how-to pages |
| PCK | SPICE planetary constants kernel |
| RM | `README.md` and `docs/reference/` |
| SIL | Software in the loop |
| TS | `docs/troubleshooting.md` |
| UM | `USER_MANUAL.md` |

## 4 Conventions (H.2.1<4>)

- **Areas, pages and buttons:** in bold (**Cancel run**). A path such as
  **Orbit › Delta-V and propellant** is an area of the navigation rail and its page.
- **Typed text and commands:** in `code`.
- **CLI syntax:** `spacemissionstudio <command> [arguments]`. Optional
  arguments are in brackets; AD1 lists every argument.
- **Units:** in each field's label or name: km, deg, s, days (AD2).

## 5 Purpose of the software (H.2.1<5>)

UM chapter 1.

The tool lets a mission analyst do the following without writing code:
- define spacecraft, orbits, ground stations and a mission sequence;
- simulate them with Basilisk, at validated accuracy (SVR and
  [docs/validation.md](../../docs/validation.md));
- analyse the results: lifetime, delta-V and propellant budgets, passes,
  link budget, Monte Carlo;
- check and analyse the spacecraft's design on its 3D model. The checks
  and analyses are: fields of view, thrusters, mass budget, launcher
  envelope, disturbance torques, blinding, shading, exposure, brightness
  and a preliminary re-entry casualty estimate;
- analyse its temperatures, plan its operations, and estimate its payloads;
- fly the spacecraft's own flight software or firmware in the loop;
- send the telemetry of a run to a ground tool, and connect it to NASA
  cFS;
- exchange orbits with other tools through CCSDS OPM, OMM and OEM, and
  build a spacecraft from an IDM-CIC model.

## 6 Referenced documentation (H.2.1<6>)

**Files the software needs:**

| File | Location | Notes |
|---|---|---|
| Basilisk 2.13.0 and its data (SPICE kernels) | Python environment; Basilisk's data cache | Installed by the installer; runs never download. The **Reference data** dialog lists every file (source, dates, SHA-256) and downloads only after asking |
| Space weather (CelesTrak SW-All, NASA MSFC prediction) | `~/.cache/SpaceMissionStudio/`. The packages do not carry it; a source checkout has a copy | Downloaded only when you agree (the **Fetch or update reference data?** card on Home at start-up, or **Settings › Reference data**) |
| IERS-based Earth orientation files (NAIF PCKs) | `~/.cache/SpaceMissionStudio/earth_orientation/` or the installation's `share/` | Optional. Without them the Earth frame is less accurate and runs say so. `spacemissionstudio earth-orientation --fetch` |
| 433 Eros ephemeris (NAIF) and shape model | `~/.cache/SpaceMissionStudio/small_bodies/`; the shape in Basilisk's data cache | Optional; only a run around Eros needs them, and it says so without them. `spacemissionstudio small-bodies --fetch` |
| ITU-R P.676-13 Part 1 data file | `~/.cache/SpaceMissionStudio/itu_p676/` or the installation's `share/` | Optional; only the link budget's gaseous attenuation (`link.atmospheric_loss: itu_r_p676`) needs it. `spacemissionstudio gaseous-attenuation --fetch` |
| NASA AE8 trapped electron maps | `~/.cache/SpaceMissionStudio/ae8/` | Optional; only the electrons of **Orbit › Radiation belts** need them. Their licence does not let a package contain them. `spacemissionstudio radiation-maps --fetch` |
| Scenario files (`.json`) | Where you save them | Your data |
| A scenario's change history (`<name>.history.jsonl`) | Beside the scenario file | Written at each save |
| Project configuration files (`.yaml`) | Where the scenario's `config_file` names them | Optional; they change the named parameters (HT `project-configuration.md`) |
| 3D model files (`.obj`, `.stl`, `.glb`, `.gltf`, STEP and Nastran meshes, IDM-CIC `.idm` models) | Where you keep them; an IDM-CIC import writes its meshes beside the scenario | Your data |
| Results (`.csv`, `provenance.json`, `.oem`) | The output folder you choose | Your data |
| Saved runs | `~/.spacemissionstudio/runs/` | **Run › History** and **Results › Compare** list the open scenario's |
| Your own satellites of the gallery | `~/.spacemissionstudio/satellites/` | Your data. **Save to gallery...** writes them, and the gallery offers them in each scenario (HT `satellite-gallery.md`) |
| Log file | `~/.spacemissionstudio/logs/` | For problem reports |
| Settings of the app | `~/.spacemissionstudio/settings.ini`; a copy where you save one | **Settings › Back up and reset** writes them to a JSON file and reads them back. They change no scenario and no result |
| Network log, offline choice | `~/.spacemissionstudio/logs/network.log`, `~/.spacemissionstudio/network.json`; an administrator's `/etc/spacemissionstudio/policy.json` or `%ProgramData%\SpaceMissionStudio\policy.json` | Every network use allowed or refused; **Settings › Network** (`docs/reference/network.md`) |

**Security and privacy:**
- The tool sends nothing about you or your work anywhere.
- Downloads go only to the sources named above, and only when you agree.
- Scenario files can contain script blocks, which run code (9.9).

## 7 Software overview

### 7.1 Software application (H.2.1<7.1>)

- Install with the `.deb` (Linux) or the `.exe` (Windows) (UM chapter 2;
  AD4), the install scripts, or from source with `pip` (GS sections 3 to 5).
- The installers contain Basilisk and most of the reference data. The app
  needs the internet once, on the first start, for the data that the
  installers may not carry.
- No other manual operation is needed.

### 7.2 Software inventory (H.2.1<7.2>)

- **Hardware:** a PC (x86-64), with no special hardware.
  - Memory: not measured systematically (SRS-R-02). A run of
    1713 days recorded every 600 s used 424 MB (template 18 made longer,
    2027-01-02). An earlier five-year run used 452 MB (HISTORY.md).
  - Disk: the audit's environment, with Basilisk and the development
    tools, took 1.4 GB. Basilisk's kernels and other reference data
    take about 117 MB (UM chapter 6), and the tool's data cache 42 MB.
  - A display for the GUI.
- **No FPGAs and no communications equipment.**

### 7.3 Software environment (H.2.1<7.3>)

```
  Operating system (Linux, Windows)
    Python 3.14 (in the installers, or a virtual environment)
      SpaceMissionStudio  --uses-->  Basilisk 2.13.0, numpy, sgp4, pyerfa, PyYAML, PySide6, plotly
      its C++ libraries and extensions of Basilisk (in the installers)
```

### 7.4 Software organization and overview of operation (H.2.1<7.4>)

- **Window layout:** UM chapter 4 (since 1.3.0, the UI overhaul,
  `docs/ui/BEFORE_AFTER.md`):
  - a navigation rail with the areas of the table below;
  - since 2.8.0, a menu bar (File, Edit, View, Go, Run, Tools, Help)
    with every command and its shortcut; **View › Menu bar** hides it;
  - a top bar with Run and the command palette (`Ctrl+K`), which also
    holds every command; the **Inspector** panel on the right and the
    **Problems** panel at the bottom;
  - the **Reference data** dialog, from the status bar or **Settings ›
    Reference data**.

  | Area | Its pages and contents |
  |---|---|
  | **Home** | Templates, recent scenarios |
  | **Scenario** | The scenario tree, with **Overview** |
  | **Run** | **Run**, **Thermal**, **Plan**, **Pipeline**, **History**, **Log** |
  | **Results** | **Overview**, **Plots**, **3D View**, **Dashboard**, **Output**, **Compare**, **Thermal**; more tabs when the run has them, for example **Relative Motion** and **Monte Carlo** |
  | **Model** | **Overview**, a page for each part of the 3D model editor (**Parts** to **Use**), **Mass and drag**, **Equipment list**, **Mass budget**, **Design checks**, **Results** |
  | **Orbit** | The orbit, its design, its control and propellant, the lifetime and disposal, the radiation belts, **Results** |
  | **Attitude** | The attitude, the sensors and actuators, the pointing budget, the controller, **Results** |
  | **Power** | The power system, the power modes, the power budget, the energy balance, **Results** |
  | **Comms** | The ground stations, the links, the radio, the link budget, the Sun outages, **Results** |
  | **Thermal** | The thermal model, its cases, the solution, the studies, **Results** |
  | **Software** | The flight software, its firmware, the SIL runs, the modules and modes |
  | **Timeline** | The passes, eclipses, burns and modes of the run |
  | **Exports** | Each file that the app writes |
  | **Settings**, **Help** | – |
- **States:**
  - **Editing:** everything available.
  - **Running:** the run controls are disabled and **Cancel run**
    (`Esc`) is enabled. Cancelling a Monte Carlo batch keeps the runs
    already finished.
  - **Degraded:**
    - without Basilisk, you can edit but not run (UM chapter 6);
    - without the Earth orientation files, runs are less accurate and
      say so;
    - without network access, everything works except downloads.

## 8 Operations manual set-up and use (H.2.1<8>)

- The tool has one role, the analyst, and no staffing.
- A typical session:
  1. Open a template or a scenario.
  2. Edit it.
  3. Check Explain (**Scenario › Overview**) and the validation messages.
  4. Run.
  5. Inspect the results.
  6. Export, and run analyses.
- **Contingency:** abort a run (9.6); recover from errors (9.8).

## 9 Reference manual

### 9.1 Operational organisation (H.2.1<9.1>)

Not applicable: SpaceMissionStudio is a desktop tool, not an operations
site. It has no schedule, operational profile or site personnel.

### 9.2 Installation procedures (H.2.1<9.2>)

- **Installers:** UM chapter 2; AD4.
  - No account or password is needed.
  - Installing the `.deb` needs administrator rights (apt). The Windows
    installer needs the rights its wizard asks for.
- **Configuration:** none is needed.
  - Data files are fetched on request (section 6).
- **Removal:**
  - Linux: `sudo apt remove spacemissionstudio`.
  - Windows: **Settings › Apps**.
  - Your scenario files, results and the `~/.cache/SpaceMissionStudio/`
    directory are not removed. Delete them by hand if you want.
- **Checking a download:** compare it with the release's published
  checksums: `sha256sum -c SHA256SUMS-linux --ignore-missing` on Linux;
  on Windows, `Get-FileHash` on the setup program against
  `SHA256SUMS-windows`.

### 9.3 Getting started (H.2.1<9.3>)

UM chapter 3 ("Your first simulation"); GS sections 6
and 7 (checking the installation, a first run in the GUI, the CLI and
Python).

**Check-list when something does not start:**
- Is Basilisk installed? **Settings › About** (**About SpaceMissionStudio**),
  the status bar or `spacemissionstudio --version` shows it.
- Is a display available (GUI)?
- Read the log file (section 6).
- GS section 9 and TS list the installation problems seen so far and
  their fixes.

### 9.4 Access and security features (H.2.1<9.4>)

The tool has no passwords, accounts or access levels. It runs with your
operating-system rights. See 9.9.

### 9.5 Normal operations (H.2.1<9.5>)

| Task | UM chapter |
|---|---|
| Choose a template, tweak it | 3 |
| Edit a scenario | 5 and 12 (each field has a tooltip with its meaning and unit; **Form · JSON** edits the file's text, with completion, each key's help, problems marked in place, rename and quick fixes) |
| Run, cancel, long runs, the run history | 6 |
| Read the results; plots, epoch and elapsed time | 7 |
| Check a scenario; trace a number | 8 |
| Save and open | 9 |
| 3D view (Results › 3D View) | 10 |
| Monte Carlo | 11 |
| Formations, navigation, data, operations planning, the 3D model, thermal, flight software | 13 to 16 |
| Lifetime, budgets, launch delays, altitude trade | 15 |
| CLI | HT (`command-line.md`); AD1 (`ICD_cli.md`) |
| CCSDS import and export | HT (`orbit-files.md`); AD1 (ICD 5.3.4); `ccsds-import`, `ccsds-export`, `run --oem` |
| IDM-CIC model import | HT (`idm-cic.md`); AD1 (ICD 5.3.12); `idm-info`, `idm-import` |

### 9.6 Normal termination (H.2.1<9.6>)

- **Close the window:** the tool refuses to close while a single run is
  in progress; cancel the run first. During a Monte Carlo batch it asks
  **Cancel and close** (the runs finished are kept) or **Keep running**.
- **Cancel run** (`Esc`; in the Run area's header and the status bar): stops a run at the next checkpoint and keeps the
  results so far. The status says "cancelled".
- **CLI:** a finished command prints its result and returns 0 (AD1).

### 9.7 Error conditions (H.2.1<9.7>)

The common error conditions are in 10.5. An error never closes the
application. It is reported as follows:
- in the GUI, at the field, or in a note (toast) with the full text in
  the Log;
- in the CLI, on standard error with a non-zero exit code.

### 9.8 Recover runs (H.2.1<9.8>)

- **Unsaved edits:** an autosave keeps them. After a crash the tool offers
  to recover them at the next start.
- **A failed run:** the message says why. The results up to the failure
  are kept. Fix the cause (10.5) and run again.
- **Damaged data files:**
  - `spacemissionstudio earth-orientation --rollback` restores the
    previous Earth files;
  - a space-weather file that does not cover a run is refused, naming the
    range, and the bundled data still works.

### 9.9 Secure installation and operation (H.2.1<9.9>)

- **Scenario files from others:** may contain **script blocks**, which run
  Python with your rights.
  - The tool asks before running them and shows their code (GUI). In the
    CLI it needs `--allow-scripts`.
  - Run script blocks only if you trust the file and have read the code.
  - Conditions (`if`/`while`) cannot run code (AD3, S-02).
- **Monte Carlo archives:** Basilisk writes them as pickle files. Do not
  load archives you did not create with Basilisk's own tools (AD3, S-04).
  **Results › Monte Carlo** and **Open Monte Carlo results...** read only the
  pickle-free summary next to them (`batch_results.npz`, `.json`).
  - `--case`, `--summarize` and `--add-cases` read only the summary and
    the `run<N>.json` files too.
  - So a batch folder from a colleague is safe in the tool. Its `.data`
    files are not safe in other tools.
- **Downloads:**
  - These happen only when you agree, and only from the sources in
    section 6.

## 10 Reference manual: commands and messages

### 10.1 Quick-reference guide (H.2.1<10.1>)

| Action | GUI | CLI |
|---|---|---|
| Validate | automatic while editing | `spacemissionstudio validate FILE` |
| Run | **Run** (`Ctrl+R`; the top bar or the Run area's header), in the run mode beside it | `spacemissionstudio run FILE --out-dir DIR [--oem] [--allow-scripts]` |
| Cancel | **Cancel run** (`Esc`) | Ctrl+C |
| Lifetime | **Orbit › Lifetime and disposal** | `spacemissionstudio lifetime FILE` |
| Budget | **Orbit › Delta-V and propellant** | `spacemissionstudio budget FILE` |
| Equipment list, power budget | **Spacecraft model › Equipment list**, **Power › Power budget** | `spacemissionstudio budgets FILE` |
| Earth orientation files | the reference-data card on Home; **Settings › Reference data** | `spacemissionstudio earth-orientation [--fetch \| --import FILES \| --rollback]` |
| CCSDS | **Import CCSDS OPM/OMM...** (a spacecraft's Orbit page); **File › Export orbits as CCSDS...** and **Tools › Check a CCSDS file...**; **Results › Plots › Export... › Export all › CCSDS ephemeris (OEM)...** | `ccsds-validate`, `ccsds-export`, `ccsds-import`, `run --oem` |
| IDM-CIC model | **3D Model... › Import IDM-CIC model...** | `idm-info FILE.idm`, `idm-import FILE.idm SCENARIO --spacecraft NAME` |
| Edit the scenario as text | **Form · JSON** (Scenario area): `Ctrl+Space` completion, `Ctrl+Shift+Space` a key's help, `F8` the next problem, `F2` rename, `F12` definition, `Ctrl+.` quick fixes, `Shift+Alt+F` format | any text editor; `spacemissionstudio validate FILE` |
| Offline mode | **Settings › Network › Work offline** | `spacemissionstudio network --offline on` |
| Design checks | **Spacecraft model › Design checks** | `spacemissionstudio check-design FILE` |
| Model analyses | The **Results** pages of the **Attitude**, **Power**, **Comms** and **Spacecraft model** areas | `spacemissionstudio model-analyses FILE` |
| Re-entry casualty estimate | **Orbit › Lifetime and disposal** | `spacemissionstudio reentry FILE` |

### 10.2 Help method (H.2.1<10.2>)

- Every field has a tooltip: meaning, unit, range.
- On the JSON page, the key at the cursor is described under the text:
  type, default, unit, meaning. `Ctrl+Space` lists what can be typed
  there.
- Validation messages name the field.
- Explain (**Scenario › Overview**) summarises what the scenario models.
- `spacemissionstudio <command> --help` lists the arguments.
- UM chapter 6 ("When a run cannot start") and chapter 7 ("The plot area
  stays blank") answer common problems.

### 10.3 Screen definitions and formats (H.2.1<10.3>)

- The window opens at 1400 × 850 and is resizable; the pages and panels
  scroll.
- No minimum screen size has been specified or tested.
- Screen layout: UM chapter 4, with screenshots in `docs/images/`.

### 10.4 Commands and operations (H.2.1<10.4>)

The CLI command language is in AD1 (`ICD_cli.md`, generated from the CLI
itself). The mission-sequence commands are in UM chapter 12 and HT
(`mission-sequence.md`):
- `propagate`, `maneuver`, `lambert_transfer`, `assignment`, `report`;
- `if`, `while`, whose conditions use the subset of 9.9;
- `script_block`.

### 10.5 Error messages (H.2.1<10.5>)

| Message (beginning) | Meaning | Action |
|---|---|---|
| `INVALID: ... <field> ...` / a red field | A value is out of range or inconsistent | Correct the named field |
| `malformed scenario structure (<where>: unexpected field 'x', ...)` | The file has a field this version does not know | Remove the field, or use the version that wrote it |
| `malformed scenario structure (<where> must be a list ([...]) / an object ({...}), not ...)` or `(<where>: missing field 'x')` | A part of the file has the wrong shape, or lacks a field it needs; `<where>` is its place, for example `spacecraft[0].sensors` | Correct that part, comparing with a template or a file the app saved |
| `Basilisk is not installed/built` | No simulation engine (exit code 2) | Install Basilisk 2.13.0 (UM chapter 2) |
| `Basilisk <v> ... results are not covered by its verification` | A Basilisk version other than 2.13.0 | Install 2.13.0, or accept unverified results |
| `Earth orientation: IAU rotation model, no IERS data installed` / `~160 m/day position error` | No IERS-based Earth files | `spacemissionstudio earth-orientation --fetch` |
| `no real space-weather data for <day>` | The run's dates are outside the data | Shorten the run, or fetch newer data |
| `script_block runs unrestricted Python ... --allow-scripts` | The scenario has script blocks | Read the code; run with consent (9.9) |
| `... is not allowed in a condition` | A condition uses an attribute or a call | Rewrite it with names, indexing and operators |
| `while loop exceeded ... iterations` | The condition never became false | Fix the condition |
| `re-entered: below 100 km` | The spacecraft re-entered; the run stopped | Expected for a decaying orbit; the results so far are kept |
| `run failed: ...` (exit code 3) | Basilisk or the engine failed | Read the message and the log; report it with the log if unclear |
| `could not write the results to <folder>` (exit code 3) | `run` cannot write to `--out-dir`; checked before the simulation | Choose a folder you can write to |
| `<folder> also holds N file(s) this run did not write` | Files from an earlier run are next to this run's results | Use an empty `--out-dir` for each run |
| `... at most 1000` / `... at most 64` / `larger than 20 MB` | The scenario exceeds a size limit (spacecraft, name length, description, file size; UM `command-line.md`) | Reduce it; real scenarios are far below the limits |
| `... STALE -- changed since the export` (`fsw-status`) / `FAIL: largest residual ...` (`sil --max-error`) (exit code 5) | The command ran; its check did not pass | Export the flight software again / look at the SIL residuals |
| `NOT REPRODUCED: N of M series differ ...` (`reproduce`, exit code 5) | The bundle's run, run again, gave other results; the lines below name each series and by how much | Read the `DIFFERS:` lines (versions, platform, data files) for the cause |
| `... is not the file the bundle was made with` / `... is not the scenario the bundle was made from` (`reproduce`, exit code 1) | A file in the bundle was changed after it was written | Use the bundle as it was sent |
| `INTERNAL ERROR: ...` (exit code 4) | A fault in SpaceMissionStudio itself, not in the input | Report it with the log file the message names |
| CCSDS `error: ... (CCSDS 502.0-B-3 <clause>)` / `warning: ...` | The message breaks a 502.0-B-3 rule | Fix the message; warnings can be accepted |

Other messages explain themselves and name what to change. A full
catalogue of every message has not been compiled; that is an open item of
this SUM.

## 11 Tutorial

### 11.1 Introduction (H.2.1<11.1>)

The UM combines the tasks (chapters 1 to 11) with reference material
(chapters 12 to 17) for novices and experts.

### 11.2 Getting started (H.2.1<11.2>)

UM chapter 1, "What is SpaceMissionStudio?", with "The parts of a
scenario": the parts of a scenario and where each is edited.

### 11.3 Using the software on a typical task (H.2.1<11.3>)

UM chapter 3, with screenshots: load a template, run it, read the results.
UM chapter 5, "Building your own scenario, step by step", builds one from
an empty scenario; templates 22 and 23 are ready-made starting points.

## 12 Analytical index (H.2.1<12>)

The table of contents of the UM serves as the index. The search of the
**Help** window finds a word in each document of the app.
