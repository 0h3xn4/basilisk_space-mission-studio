SpaceMissionStudio 2.34.0 brings your own flight software closer to the simulation. You can start it in Python or C++, not only in C. You can send it commands during a run, watch its messages in ground software, and fly it in each case of a Monte Carlo batch. You can also choose the modules and the pointing modes of a spacecraft's flight software.

The release has more physics. The app now gives the radiation dose behind an aluminium shield. The Moon, Venus, Mercury and Jupiter have a detailed gravity field, and the sunlight that the Earth reflects can push a spacecraft. In the ray-traced thermal model, Sun-tracking arrays turn. The power modes of a budget can be the load of a run, and one report holds all budgets.

**One thermal result changes.** Ray-traced **Arrays** (**Thermal model › Solver › Ray-traced radiation**) on a 3D model that also draws the fixed solar wings gave temperatures that were far too low. The wings of template 27 came out at about -256 °C, and are now between -72 °C and +90 °C. If you solved such a model with 2.32.0 or 2.33.0, solve it again. **Arrays** is off by default, and no template uses it. No other result of the app changes.

A scenario saved with 2.34.0 uses schema version 36 (2.33.0 used version 33). **2.33.0 and earlier cannot open it.** Every older file still opens.

## Who should update

- **Everyone who used ray-traced Arrays in 2.32.0 or 2.33.0** on a 3D model with drawn solar wings: update, and solve the thermal model again.
- **Everyone who writes flight software:** starters in Python and C++, commands and events, live telemetry packets, several spacecraft in one run, and Monte Carlo batches with your program.
- **Everyone who builds firmware with their own tools:** the app can run your Makefile or CMake project, after you agree to its commands.
- **Everyone who plans missions to the Moon, Venus, Mercury or Jupiter:** the gravity field is no longer a point mass.
- **Everyone who used Copy as script** with a gravity order below the degree: the script now flies the same field as the app. Copy it again.
- **Everyone who works with budgets:** one report as PDF, Markdown or CSV, and the system modes of the power budget in a run.
- **Compatibility:** the scenario file goes from schema version 33 to 36. **A file saved with 2.34.0 does not open in 2.33.0 or earlier.** Every file saved with an earlier version opens. A team that shares files updates together.
- **The installers:** on Linux, `apt install ./spacemissionstudio_2.34.0_amd64.deb` replaces 2.33.0. On Windows, run `spacemissionstudio-2.34.0-setup.exe`; it needs no file from Microsoft. Check each file against `SHA256SUMS-linux` or `SHA256SUMS-windows`, or its signed provenance with `gh attestation verify <file> --repo 0h3xn4/basilisk_space-mission-studio`.

## Downloads

| System | File | Size |
|---|---|---|
| Linux x86_64 (Ubuntu 22.04, Debian 12 or later) | `spacemissionstudio_2.34.0_amd64.deb` | 499 MB (1.82 GB installed) |
| Windows 10 or 11, x64 | `spacemissionstudio-2.34.0-setup.exe` | 459 MB |
| Python developers (Linux, Windows) | `spacemissionstudio-2.34.0-py3-none-any.whl`, `spacemissionstudio-2.34.0.tar.gz` | 11.9 MB, 12.6 MB |
| Software bill of materials (CycloneDX 1.6) | `spacemissionstudio_2.34.0_amd64.cdx.json`, `spacemissionstudio-2.34.0-setup.cdx.json` | |
| Checksums | `SHA256SUMS-linux`, `SHA256SUMS-windows` | |

## Install or upgrade

**Linux:** install the `.deb` from a terminal; it replaces an installed SpaceMissionStudio package.

```bash
sudo apt install ./spacemissionstudio_2.34.0_amd64.deb
```

A final `N: Download is performed unsandboxed as root ...` line from apt is harmless.

**Windows:** run `spacemissionstudio-2.34.0-setup.exe`. It replaces an installed version and needs no administrator rights. The setup program is not signed with a certificate, so Windows may ask before it starts: choose **More info**, then **Run anyway**. It was added to this release after the Linux package.

Then start **SpaceMissionStudio** from the application menu or the Start Menu.

## Check your download

```bash
sha256sum -c SHA256SUMS-linux --ignore-missing          # Linux
certutil -hashfile spacemissionstudio-2.34.0-setup.exe SHA256    # Windows
```

| File | SHA-256 |
|---|---|
| `spacemissionstudio_2.34.0_amd64.deb` | `d6d0f30f5dc05668e0e2df2df04f8b38a00ec68137a84844f256174e6ccb7e22` |
| `spacemissionstudio-2.34.0-setup.exe` | `4acac7e9c57ebbde7e80292a02e6fb2307ea63679b9c3b209c3dfdb68601f528` |

## What's new

### Added

- **Commands to your flight software, and events back.** A scenario's `firmware.sil` entry can hold timed `commands`. A program in the loop declares the commands it takes, and takes or refuses each at its step. It can also report events. The comparison lists both in the tab **Commands and events**, and so do the report, the `sil` summary and the replay. Python checks get `await_event` and `assert_no_event`; programs without commands run as before (SW-19).
- **The push of the Earth's albedo and infrared on the orbit.** A spacecraft can now feel the sunlight that the Earth reflects and the infrared that it emits (`earth_radiation_pressure`, schema 34; Spacecraft editor › Atmospheric drag / solar radiation pressure). It is off unless you turn it on, so saved scenarios give the same results. The fluxes come from Basilisk's `earthRadiationModel`. The force uses the solar pressure's area and coefficient, or its facets and their shadows.

  **Scenario › Environment › Force model** and **Explain** list it.

  Two new series give the fluxes and the force. In a 550 km orbit the push is about 36 % of the mean solar pressure, near the 38 % published for GRACE (ERP-1 to ERP-9).
- **Gravity harmonics for the Moon, Venus, Mercury and Jupiter.** Scenario › Environment, **Enable spherical-harmonics gravity**, now works for each central body but the Sun and Eros: the Moon with GRGM900C to degree 180, Mercury with HgM008 to 100, Venus with MGNP180U to 70, and Jupiter with the zonal terms J2 to J10 of JUP365. The files are in the app. The fields of the Moon and Mercury are read in their own axes. A lunar polar orbit at 100 km is 4 m from the reference after one day, and 68 m with SPICE's axes alone.
- **Magnetometers and torque rods around Mercury and Jupiter.** A magnetometer, magnetic momentum management, a residual dipole and momentum-bias torque rods read a dipole field at the planet's centre, Basilisk's `magneticFieldCenteredDipole`. The Moon, Venus, Mars and the Sun have no field model and are refused, as before. Scenarios that use the new fields need this version (schema version 35).
- **Choose the modules and pointing modes of a spacecraft's flight software (SW-22).** Software › Modules and modes adds modules of Basilisk's flight software: a rate-based steering law with its servo, a controller without an integral term, a torque filter, and turns of the reference attitude. It also adds further pointing modes, and changes between them on the pointing error, the rates, the wheels, the battery, the Sun or the time. The C export and SIL take the modules. A scenario without them runs as before. Scenario files now have schema version 36.
- **Write your flight software in Python or C++** (FSW review SW-17). The export of a spacecraft's flight software has two new starters beside the C adapter, with the same ports. `python/fsw_starter.py` needs no compiler: choose the file as the program of a SIL run, and the app runs it with its own Python. `cpp/fsw_starter.cpp` builds with `-DFSW_BUILD_CPP=ON`. An exception in either stops the run, and the app shows its text.
- **The flight software's interfaces for other tools** (FSW review SW-18). The export has `icd.json`, the interface document as data, and `icd.xtce.xml`, one CCSDS packet per message in XTCE 1.2 for ground software. Exports made before stay up to date.
- **Build firmware with your own Makefile or CMake project (SW-20).** Software › Firmware › Setup has "Own build commands" and "Program they make". The app shows the exact commands and the folder before it runs them, and asks again when either changes. They run in a copy of your folder. The app gives your build its own files as a CMake list and a Makefile list. `fil build`, `fil test` and `sil --wheel-firmware` take `--run-build-commands`.
- **The radiation dose behind an aluminium shield** (DOSE-1 to DOSE-10). **Orbit › Radiation belts** has a new tab, **Dose**. It shows the dose of the trapped protons and electrons, and of the X-rays that the electrons make, for each thickness from 0.05 to 100 mm. You choose the material that takes up the dose, the shape of the shield and the length of the mission. The new command is `radiation-dose`. The tables are those of NIST's SHIELDOSE-2, and the result agrees with NIST's program. Solar particles and cosmic rays are not in the dose. Without the electron maps, the app gives the dose of the protons and no total. No result of a run and no scenario format changes. See `docs/models/radiation-dose.md`.
- **Several spacecraft with flight software in one SIL run.** **Also fly** on the SIL form adds the program of each other spacecraft, and so does `sil --also SPACECRAFT=PROGRAM`. All programs step together. Each spacecraft has its own comparison, criteria and record (SW-25).
- **Your flight software in every case of a Monte Carlo batch.** Tick **Fly every case with your flight software in the loop**, or use `monte-carlo --sil SPACECRAFT=PROGRAM`. The largest residual, the dropped steps and the requirement criteria become outcomes of the batch. A case whose program crashes is a failed case with its reason in `run<N>.flight-software.txt`. **Run this case** flies it again with the program (SW-24).
- **The run can draw the system modes of the power budget.** On **Power › Power modes**, choose the system mode that the run starts in, with or without margins. The battery then sees the load of that mode, not one constant load. A Mission Sequence step (controller **power**) changes the mode. An attitude mode can have a hold power, which adds to the load while the spacecraft holds it. The operations planner, the thermal model and the firmware bench use the same load. By default, nothing changes (B-27 to B-33).
- **Eb/N0 values and attenuation tables for the downlink.** The new page **Comms › Eb/N0 and attenuation** holds the Eb/N0 that a modulation and coding need, and the loss on the path over the elevation. The downlink uses the entries that you choose, in the run, the plan and every link budget. **Add published values** gives 18 values from ECSS, from JPL and for uncoded BPSK, each with its source (B-34 to B-37).
- **One budget report as PDF, Markdown or CSV.** **File › Export budget report...** writes the mass, power, pointing and link budgets of every spacecraft, with a summary, the findings and the provenance. The command is `budgets --report FILE`, and the Python function is `api.budget_report` (B-38, B-39).
- **Watch a SIL run in ground software.** **Telemetry to UDP port** on the SIL form, or `sil --telemetry-port PORT`, sends the run's messages live as CCSDS space packets to this computer. Yamcs, COSMOS or Open MCT can read them with the export's `icd.xtce.xml`. It is off by default (SW-21).
- **Sun-tracking arrays turn in the ray-traced thermal model** (decisions MA-01 to MA-04). **Thermal model › Solver › Ray-traced radiation › Driven arrays** traces each array on a drive at the angle the run recorded at each time. The array then shades the bus and is shaded by it, and hides the planet from faces behind it. It also exchanges heat with the faces it sees, averaged over the pass. The option is off by default and needs **Arrays**, and it saves the thermal model as version
  12. Without it, results do not change.

### Changed

- **The `budgets` section is at version 4.** Older sections open as before and give the same results. Version 2.33.0 and earlier cannot open a scenario that has a version 4 section.

### Fixed

- **The installers name the libraries inside Basilisk.** MuJoCo, OpenCV, Protocol Buffers, ZeroMQ, Eigen, CSPICE, FlatBuffers, libjpeg, libpng and zlib come inside Basilisk's packages, which carry no licence text for them. The notices of the `.deb` and of the Windows setup program now have each one with its licence (decision LIC-1). The installers before 2.34.0 had these libraries without the notices.
- **A low orbit around the Moon or Mercury no longer "re-enters".** Below 100 km, a run said that the spacecraft had re-entered and that its results were not physical. The Moon and Mercury have no atmosphere, so that was wrong. A run there now warns only when the spacecraft goes below the surface (GF-7). The computed orbit does not change.
- **Copy as script keeps the order of the gravity field.** A script of a scenario with an order below the degree (`gravity.central_body_order`) flew the full field.
- **The JSON page offers the fixed choices of the firmware section.** The kinds of faults, buses, cases, metrics and warnings had no choices, and their help named them as references.
- **`install.ps1` no longer reports a failed installation when only the download of the support data failed.** The script went on and said what to do, but left the exit code of the download for its caller. The command `spacemissionstudio kernels-status` downloads the data later.
- **Ray-traced arrays no longer sit inside the wings drawn for them** (decision MA-05). With **Arrays** on, a 3D model's drawn wing stayed in the traced scene beside the array's panel. The panel then got no sunlight and saw no space, so the wings came out far too cold (about -256 deg C in template 27). The parts drawn for a traced array now leave the scene. If you used ray-traced **Arrays** in 2.32.0 or 2.33.0 on a model with drawn wings, solve it again.

### Documentation

- **The merge of System Budget Studio is finished.** Its repository no longer exists, so the documents name it as an earlier tool. The import of its project folders is dropped (B-40).
- **The documents describe version 2.34.0.** Both READMEs, the User Manual, the how-to guides and the reference pages cover the new functions: the radiation dose, the budget report, the system modes in a run, the starters in C, C++ and Python, and your own firmware build. Two new pictures show the tab **Dose** and the page **Modules and modes**.
- **The template descriptions name the pages of today.** The descriptions of 16 templates named pages that had moved, such as "Reports" and "Budgets".

## What the installer contains

- **Software:**
  - Python 3.14.8 (python-build-standalone); on Windows 3.14.11;
  - Basilisk 2.12.0, the version the app is verified against;
  - PySide6 6.11.2 (on Windows 6.12.1) and every other package, at the versions the tests ran with.
  - On Windows, Python, Qt, NumPy, pandas and Basilisk are built with the open-source compiler GCC, from the archive [windows-stack-1](https://github.com/0h3xn4/basilisk_space-mission-studio/releases/tag/windows-stack-1). The sources of its LGPL libraries are on that page.
  - On Linux, every package was installed hash-checked: each file had to match the SHA-256 recorded in `packaging/constraints-hashes.txt`, and none was built from source. The bills of materials list each package, the file installed and its SHA-256, and each data file.
- **Reference data:**
  - the SPICE kernels;
  - the gravity fields of the Moon, Venus, Mercury and Jupiter;
  - the magnetic field model;
  - the measured Earth orientation files, current on the build day.
- **Fetched on the first start:** the Earth's gravity field, the albedo maps, the atmosphere tables and the space weather. We do not have the clear right to pass them on, so the installers leave them out. The app asks first. (An earlier version of this page said that the installer holds them.)
- **Documents:** the 22 PDF editions, from the User Manual to the ECSS documents; the release has no separate PDF files. Linux: `/usr/share/doc/spacemissionstudio/pdf/`. In the app: Help › **PDF documents**.
- **Still downloaded on request:** the asteroid Eros files (Reference data, **Small bodies**) and newer space weather.

## How this release was checked

The release workflow ([run](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52046181081)) built every file and installed the `.deb`:

- **Linux:** it installed the `.deb` with the network cut off and an empty data cache, then:
  - checked the version and every reference-data file;
  - validated every template and ran template 01 from the bundled data;
  - found the Earth orientation files;
  - opened the main window.
- **Windows** ([run](https://github.com/0h3xn4/basilisk_space-mission-studio/actions/runs/52187130377)): the setup program holds the wheel of this release, checked against its SHA-256. The run installed it silently, checked every reference-data file and ran template 01. Then it ran every template and compared the numbers with the results recorded for 2.34.0.
- **Tests:** the whole test suite passed on the tagged commit on Linux and Windows, with lint, the document checks and a check of every pinned package against the known-vulnerability databases (pip-audit).
- **Checksums:** every attached file was checked against `SHA256SUMS-linux` or `SHA256SUMS-windows`.

## Known limits

- **Linux on ARM (aarch64):** no installer; use the wheel and `packaging/install.sh`.
- **Short thruster pulses come out wrong with the integrator rkf78** (K-59). It gives a pulse shorter than a dynamics step the wrong strength. Template 11 then ends its first minute 37.6° from its target instead of 20.2°. Choose **rkf45** in **Propagation setup** for a spacecraft with thruster control. Version 2.35.0 corrects this.
- **The 3D view of the model editor can stay without an answer on Windows.** This is rare: it happened in one of six full test runs with this build of Python and Qt, and twice in December with the earlier Windows version. The web page of the view did not answer within 20 seconds. Close the editor's window and open it again.
- **Sensor noise on Windows has other values than in 2.33.0** for the same seed, because of the new compiler. The values of the gyro and the magnetometer also differ from those on Linux.
- **NumPy's developers call builds for Windows with GCC experimental.** NumPy's own tests ran on this one. The few that fail are listed with their reasons in `packaging/windows/gcc/known-test-failures.txt`.
- **Settings › Firmware still looks for Visual Studio on Windows** and uses its compiler if you have it. The app does not need it, and the search goes in 2.35.0.
- **The radiation dose is of the trapped particles only.** Solar particles and cosmic rays are not in it. The shield is aluminium, with one thickness on all sides. The electron maps need a download, because their licence does not let the app contain them. Without them the app gives the dose of the protons and no total.
- **The gravity fields beyond the Earth have limits.** The Moon's stops at degree 180 and Jupiter's has the zonal terms J2 to J10 only. The dipole field of Mercury and Jupiter leaves out the higher terms and the currents around the planet.
- **The push of the Earth's albedo and infrared is simple.** The albedo and the infrared are constant, with no map, clouds or seasons.
- **Driven arrays exchange heat as an average over the pass.** The radiation exchange works on lumped models only.
- **A SIL run does not run the Mission Sequence.** The export and SIL take the modules that you choose, but not the further pointing modes.
- **Firmware in the loop runs on your computer, not on your board.** It shows errors in the code's logic. It does not show the timing, the registers or the drivers of the target processor.
- **The DE440 ephemeris is a download** (114 MiB). DE430 stays the default.
- **`dp87` is for orbit-only runs.** A full-attitude run refuses it: it needs short steps.
- **Meshed thermal solves take longer.** Template 33 with heater sizing takes about 2 minutes (lumped: 17 s), and template 48 about 7 minutes (lumped: about 4.5 minutes).
- **STEP import needs the optional reader:** `pip install "spacemissionstudio[step]"`. The installers do not carry it, and it cannot be added to the Windows setup program.
- **A Monte Carlo batch has no signature.** The app cannot tell if someone changed the numbers in the summary of a batch that you received.
- **The coarse sun sensors and the thermal sensor read the eclipse a little behind their own time:** half a step with rkf78 and dp87, and a whole step with the other integrators. Their output differs only in the one step at a shadow entry or exit (decisions SIM6-1, AR-8).

The full change list is in [`CHANGELOG.md`](https://github.com/0h3xn4/basilisk_space-mission-studio/blob/spacemissionstudio-v2.34.0/SpaceMissionStudio/CHANGELOG.md), and how the installers are built is in [`packaging/README.md`](https://github.com/0h3xn4/basilisk_space-mission-studio/blob/spacemissionstudio-v2.34.0/SpaceMissionStudio/packaging/README.md).

